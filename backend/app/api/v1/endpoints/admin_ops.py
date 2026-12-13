import csv
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import io
import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import STAFF_ROLES, AuthContext, require_any_role
from app.core.cache import catalog_cache
from app.core.circuit_breaker import circuits
from app.core.config import settings
from app.core.metrics import metrics
from app.core.rate_limit import DEFAULT_POLICIES, RateLimitPolicy, rate_limiter
from app.core.redis_client import check_redis_health
from app.core.security import hash_password
from app.database.session import get_db
from app.models.catalog import Product, ProductVariant
from app.models.commerce import (
    Address,
    AdminAuditLog,
    AdminNotification,
    Coupon,
    CustomerNote,
    HomepageBlock,
    Inventory,
    Order,
    OrderItem,
    Payment,
    PaymentWebhookEvent,
    Refund,
    Review,
    Shipment,
    StoreSetting,
)
from app.models.identity import Role, User
from app.schemas.admin import (
    AdminCustomerSummary,
    AdminNotificationRead,
    AdminReviewModerationRequest,
    AdminReviewRead,
    CustomerNoteCreate,
    CustomerNoteRead,
    CustomerSuspendRequest,
    HomepageBlockInput,
    HomepageBlockRead,
    StaffCreateRequest,
    StaffRolesUpdateRequest,
    StoreSettingRead,
    StoreSettingUpdate,
)
from app.schemas.auth import UserRead
from app.services.auth import user_payload
from app.services.commerce import OrderService

router = APIRouter(prefix="/admin", tags=["admin-ops"])
homepage_public_router = APIRouter(prefix="/homepage", tags=["homepage"])
Database = Annotated[Session, Depends(get_db)]

AdminUser = Annotated[AuthContext, Depends(require_any_role(*STAFF_ROLES))]
StaffCsrf = Annotated[AuthContext, Depends(require_any_role(*STAFF_ROLES, csrf=True))]
ProductCsrf = Annotated[AuthContext, Depends(require_any_role("product_manager", csrf=True))]
SupportCsrf = Annotated[AuthContext, Depends(require_any_role("customer_support", csrf=True))]
SuperAdminUser = Annotated[AuthContext, Depends(require_any_role("super_admin"))]
SuperAdminCsrf = Annotated[AuthContext, Depends(require_any_role("super_admin", csrf=True))]


def _log_admin(
    db: Session,
    admin_user_id: UUID,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        AdminAuditLog(
            admin_user_id=admin_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=json.dumps(details) if details else None,
        )
    )


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _period_bounds(
    period: str, start_date: str | None = None, end_date: str | None = None
) -> tuple[datetime, datetime]:
    now = datetime.now(UTC)
    today_start = datetime(now.year, now.month, now.day, tzinfo=UTC)
    if period == "today":
        return today_start, now
    if period == "yesterday":
        return today_start - timedelta(days=1), today_start
    if period == "7d":
        return now - timedelta(days=7), now
    if period == "this_month":
        return datetime(now.year, now.month, 1, tzinfo=UTC), now
    if period == "last_month":
        first_this = datetime(now.year, now.month, 1, tzinfo=UTC)
        last_prev = first_this - timedelta(days=1)
        return datetime(last_prev.year, last_prev.month, 1, tzinfo=UTC), first_this
    if period == "yearly":
        return now - timedelta(days=365), now
    if period == "custom" and start_date:
        try:
            s = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            e = datetime.fromisoformat(end_date.replace("Z", "+00:00")) if end_date else now
            return _utc(s), _utc(e)
        except ValueError:
            pass
    return now - timedelta(days=30), now


# --- Public Homepage CMS ---

@homepage_public_router.get("", response_model=list[HomepageBlockRead])
def public_homepage_blocks(db: Database) -> list[HomepageBlockRead]:
    cached = catalog_cache.get("vael:homepage")
    if cached is not None:
        return [HomepageBlockRead.model_validate(item) for item in cached]
    rows = db.scalars(
        select(HomepageBlock)
        .where(HomepageBlock.is_published.is_(True))
        .order_by(HomepageBlock.display_order, HomepageBlock.section_key)
    )
    result = [HomepageBlockRead.model_validate(r) for r in rows]
    catalog_cache.set(
        "vael:homepage",
        [item.model_dump(mode="json") for item in result],
        ttl_seconds=settings.CACHE_CATALOG_TTL_SECONDS,
    )
    return result


# --- Business Analytics ---

@router.get("/analytics")
def admin_analytics(
    _: AdminUser,
    db: Database,
    period: str = Query(default="30d"),
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    start_dt, end_dt = _period_bounds(period, start_date, end_date)
    all_orders = list(
        db.scalars(select(Order).options(selectinload(Order.items))).unique()
    )
    period_orders = [o for o in all_orders if start_dt <= _utc(o.created_at) <= end_dt]

    valid_sales_orders = [
        o for o in period_orders if o.status != "cancelled" and o.payment_status in {"paid", "cod_collected"}
    ]
    total_revenue = sum((Decimal(str(o.grand_total)) for o in valid_sales_orders), Decimal("0.00"))
    refunds = list(db.scalars(select(Refund)))
    period_refunds = [
        r for r in refunds if start_dt <= _utc(r.created_at) <= end_dt and r.status == "processed"
    ]
    refunded_total = sum((Decimal(str(r.amount)) for r in period_refunds), Decimal("0.00"))
    net_revenue = max(Decimal("0.00"), total_revenue - refunded_total)
    aov = (total_revenue / len(valid_sales_orders)).quantize(Decimal("0.01")) if valid_sales_orders else Decimal("0.00")

    daily_buckets: dict[str, dict] = defaultdict(lambda: {"date": "", "revenue": 0.0, "orders": 0})
    for o in period_orders:
        if o.status == "cancelled":
            continue
        day_key = _utc(o.created_at).strftime("%Y-%m-%d")
        bucket = daily_buckets[day_key]
        bucket["date"] = day_key
        bucket["orders"] += 1
        if o.payment_status in {"paid", "cod_collected"}:
            bucket["revenue"] += float(o.grand_total)

    status_counts: dict[str, int] = defaultdict(int)
    for o in period_orders:
        status_counts[o.status] += 1

    product_sales: dict[str, dict] = defaultdict(lambda: {"name": "", "units": 0, "revenue": 0.0})
    for o in period_orders:
        if o.status == "cancelled":
            continue
        for item in o.items:
            entry = product_sales[str(item.product_id)]
            entry["name"] = item.product_name
            entry["units"] += item.quantity
            entry["revenue"] += float(item.line_total)

    top_products = sorted(product_sales.values(), key=lambda x: x["revenue"], reverse=True)[:8]

    customers = list(
        db.scalars(select(User).options(selectinload(User.roles))).unique()
    )
    customer_users = [u for u in customers if "customer" in {r.name for r in u.roles}]
    order_count_by_user: dict[UUID, int] = defaultdict(int)
    for o in all_orders:
        order_count_by_user[o.user_id] += 1

    payments = list(db.scalars(select(Payment)))
    payment_summary = {
        "captured": sum(1 for p in payments if p.status == "captured"),
        "failed": sum(1 for p in payments if p.status == "failed"),
        "pending": sum(1 for p in payments if p.status in {"pending", "cod_due"}),
        "cod_orders": sum(1 for o in period_orders if o.payment_method == "cod"),
    }

    low_stock_count = sum(
        1
        for inv in db.scalars(select(Inventory))
        if max(0, inv.quantity - inv.reserved_quantity) <= inv.low_stock_threshold
    )
    return {
        "period": period,
        "overview": {
            "total_revenue": float(total_revenue),
            "net_revenue": float(net_revenue),
            "refunded_total": float(refunded_total),
            "order_count": len(period_orders),
            "average_order_value": float(aov),
            "total_products": len(list(db.scalars(select(Product)))),
            "low_stock_products": low_stock_count,
            "pending_refund_requests": sum(1 for r in refunds if r.status == "requested"),
            "cancelled_orders": sum(1 for o in period_orders if o.status == "cancelled"),
            "processing_orders": sum(1 for o in period_orders if o.status in {"confirmed", "processing", "packed"}),
            "delivered_orders": sum(1 for o in period_orders if o.status == "delivered"),
        },
        "sales_series": [daily_buckets[k] for k in sorted(daily_buckets.keys())],
        "orders_by_status": dict(status_counts),
        "top_products": top_products,
        "customer_metrics": {
            "total_customers": len(customer_users),
            "new_customers": sum(1 for u in customer_users if start_dt <= _utc(u.created_at) <= end_dt),
            "verified_customers": sum(1 for u in customer_users if u.is_verified),
            "repeat_customers": sum(1 for u in customer_users if order_count_by_user[u.id] > 1),
        },
        "payment_summary": payment_summary,
    }


# --- Customer Management ---

@router.get("/customers/summary", response_model=list[AdminCustomerSummary])
def admin_customers_summary(
    _: AdminUser,
    db: Database,
    q: str | None = None,
    verified: bool | None = None,
) -> list[AdminCustomerSummary]:
    users = list(db.scalars(select(User).options(selectinload(User.roles)).order_by(User.created_at.desc())).unique())
    orders = list(db.scalars(select(Order)))
    stats: dict[UUID, dict] = defaultdict(lambda: {"count": 0, "spent": Decimal("0.00"), "last": None})
    for o in orders:
        st = stats[o.user_id]
        st["count"] += 1
        if o.status != "cancelled":
            st["spent"] += Decimal(str(o.grand_total))
        if st["last"] is None or _utc(o.created_at) > _utc(st["last"]):
            st["last"] = o.created_at

    result: list[AdminCustomerSummary] = []
    search = q.strip().lower() if q else ""
    for u in users:
        if search and search not in u.full_name.lower() and search not in u.email.lower() and search not in (u.phone or "").lower():
            continue
        if verified is not None and u.is_verified != verified:
            continue
        st = stats[u.id]
        result.append(
            AdminCustomerSummary(
                id=u.id,
                full_name=u.full_name,
                email=u.email,
                phone=u.phone,
                is_active=u.is_active,
                is_verified=u.is_verified,
                is_mobile_verified=u.is_mobile_verified,
                suspended_reason=u.suspended_reason,
                roles=sorted(r.name for r in u.roles),
                total_orders=st["count"],
                total_spent=st["spent"],
                last_order_at=st["last"],
                created_at=u.created_at,
            )
        )
    return result


@router.get("/customers/{user_id}")
def admin_customer_detail(user_id: UUID, _: AdminUser, db: Database) -> dict:
    user = db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    addresses = list(db.scalars(select(Address).where(Address.user_id == user_id)))
    orders = list(
        db.scalars(
            OrderService._order_query().where(Order.user_id == user_id).order_by(Order.created_at.desc())
        ).unique()
    )
    notes = list(
        db.scalars(select(CustomerNote).where(CustomerNote.user_id == user_id).order_by(CustomerNote.created_at.desc()))
    )
    return {
        "profile": {
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "is_active": user.is_active,
            "is_verified": user.is_verified,
            "is_mobile_verified": user.is_mobile_verified,
            "email_verified_at": user.email_verified_at.isoformat() if user.email_verified_at else None,
            "mobile_verified_at": user.mobile_verified_at.isoformat() if user.mobile_verified_at else None,
            "suspended_reason": user.suspended_reason,
            "roles": sorted(r.name for r in user.roles),
            "created_at": user.created_at.isoformat(),
        },
        "addresses": [
            {
                "id": str(a.id),
                "full_name": a.full_name,
                "phone": a.phone,
                "line1": a.line1,
                "line2": a.line2,
                "city": a.city,
                "state": a.state,
                "postal_code": a.postal_code,
                "country": "India",
                "is_default": a.is_default,
            }
            for a in addresses
        ],
        "orders": [OrderService(db).serialize_order(o).model_dump() for o in orders],
        "notes": [CustomerNoteRead.model_validate(n).model_dump() for n in notes],
    }


@router.patch("/customers/{user_id}/status")
def admin_update_customer_status(
    user_id: UUID, data: CustomerSuspendRequest, context: SupportCsrf, db: Database
) -> dict:
    user = db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    user.is_active = data.is_active
    user.suspended_reason = None if data.is_active else (data.reason or "Suspended by administrator")
    _log_admin(
        db,
        context.user.id,
        "customer.reactivate" if data.is_active else "customer.suspend",
        "user",
        str(user.id),
        {"reason": user.suspended_reason},
    )
    db.commit()
    return {"id": str(user.id), "is_active": user.is_active, "suspended_reason": user.suspended_reason}


@router.post("/customers/{user_id}/notes", response_model=CustomerNoteRead, status_code=status.HTTP_201_CREATED)
def admin_add_customer_note(
    user_id: UUID, data: CustomerNoteCreate, context: SupportCsrf, db: Database
) -> CustomerNoteRead:
    user = db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    note = CustomerNote(user_id=user.id, author_admin_id=context.user.id, note=data.note.strip())
    db.add(note)
    _log_admin(db, context.user.id, "customer.note", "user", str(user.id))
    db.commit()
    db.refresh(note)
    return CustomerNoteRead.model_validate(note)


# --- Payments & Shipments ---

@router.get("/payments")
def admin_list_payments(_: AdminUser, db: Database, status_filter: str | None = Query(default=None, alias="status")) -> list[dict]:
    stmt = select(Payment).order_by(Payment.created_at.desc())
    if status_filter:
        stmt = stmt.where(Payment.status == status_filter)
    payments = list(db.scalars(stmt))
    orders_map = {o.id: o for o in db.scalars(select(Order)).all()}
    users_map = {u.id: u for u in db.scalars(select(User)).all()}
    return [
        {
            "id": str(p.id),
            "order_id": str(p.order_id),
            "order_number": orders_map[p.order_id].order_number if p.order_id in orders_map else "",
            "customer_name": (
                users_map[orders_map[p.order_id].user_id].full_name
                if p.order_id in orders_map and orders_map[p.order_id].user_id in users_map
                else ""
            ),
            "customer_email": (
                users_map[orders_map[p.order_id].user_id].email
                if p.order_id in orders_map and orders_map[p.order_id].user_id in users_map
                else ""
            ),
            "provider": p.provider,
            "provider_order_id": p.provider_order_id,
            "provider_payment_id": p.provider_payment_id,
            "amount": float(p.amount),
            "currency": p.currency,
            "status": p.status,
            "verified_at": p.verified_at.isoformat() if p.verified_at else None,
            "failure_reason": p.failure_reason,
            "created_at": p.created_at.isoformat(),
        }
        for p in payments
    ]


@router.get("/payments/webhooks")
def admin_payment_webhooks(_: AdminUser, db: Database, limit: int = Query(default=50, ge=1, le=200)) -> list[dict]:
    rows = db.scalars(select(PaymentWebhookEvent).order_by(PaymentWebhookEvent.processed_at.desc()).limit(limit))
    return [
        {
            "id": str(w.id),
            "provider": w.provider,
            "event_id": w.event_id,
            "event_type": w.event_type,
            "payload_hash": w.payload_hash,
            "processed_at": w.processed_at.isoformat(),
        }
        for w in rows
    ]


@router.get("/shipments")
def admin_list_shipments(_: AdminUser, db: Database) -> list[dict]:
    rows = list(db.scalars(select(Shipment).order_by(Shipment.created_at.desc())))
    orders_map = {o.id: o for o in db.scalars(select(Order)).all()}
    addr_map = {a.id: a for a in db.scalars(select(Address)).all()}
    return [
        {
            "id": str(s.id),
            "order_id": str(s.order_id),
            "order_number": orders_map[s.order_id].order_number if s.order_id in orders_map else "",
            "recipient": (
                addr_map[orders_map[s.order_id].address_id].full_name
                if s.order_id in orders_map and orders_map[s.order_id].address_id in addr_map
                else ""
            ),
            "postal_code": (
                addr_map[orders_map[s.order_id].address_id].postal_code
                if s.order_id in orders_map and orders_map[s.order_id].address_id in addr_map
                else ""
            ),
            "provider": s.provider,
            "courier_name": s.courier_name,
            "tracking_number": s.tracking_number,
            "status": s.status,
            "estimated_delivery_at": s.estimated_delivery_at.isoformat() if s.estimated_delivery_at else None,
            "created_at": s.created_at.isoformat(),
        }
        for s in rows
    ]


# --- Reviews Moderation ---

@router.get("/reviews", response_model=list[AdminReviewRead])
def admin_list_reviews(_: AdminUser, db: Database, approved: bool | None = None) -> list[AdminReviewRead]:
    stmt = select(Review).options(selectinload(Review.user)).order_by(Review.created_at.desc())
    if approved is not None:
        stmt = stmt.where(Review.is_approved.is_(approved))
    reviews = list(db.scalars(stmt))
    product_map = {p.id: p for p in db.scalars(select(Product)).all()}
    return [
        AdminReviewRead(
            id=r.id,
            product_slug=product_map[r.product_id].slug if r.product_id in product_map else "",
            product_name=product_map[r.product_id].name if r.product_id in product_map else "Product",
            author_name=r.user.full_name if r.user else "Customer",
            author_email=r.user.email if r.user else "",
            rating=r.rating,
            title=r.title,
            body=r.body,
            is_verified_purchase=r.is_verified_purchase,
            is_approved=r.is_approved,
            admin_reply=r.admin_reply,
            created_at=r.created_at,
        )
        for r in reviews
    ]


@router.patch("/reviews/{review_id}", response_model=AdminReviewRead)
def admin_moderate_review(
    review_id: UUID, data: AdminReviewModerationRequest, context: SupportCsrf, db: Database
) -> AdminReviewRead:
    review = db.scalar(select(Review).options(selectinload(Review.user)).where(Review.id == review_id))
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    if data.is_approved is not None:
        review.is_approved = data.is_approved
    if data.admin_reply is not None:
        review.admin_reply = data.admin_reply.strip() or None
    _log_admin(
        db,
        context.user.id,
        "review.moderate",
        "review",
        str(review.id),
        data.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(review)
    product = db.scalar(select(Product).where(Product.id == review.product_id))
    return AdminReviewRead(
        id=review.id,
        product_slug=product.slug if product else "",
        product_name=product.name if product else "Product",
        author_name=review.user.full_name if review.user else "Customer",
        author_email=review.user.email if review.user else "",
        rating=review.rating,
        title=review.title,
        body=review.body,
        is_verified_purchase=review.is_verified_purchase,
        is_approved=review.is_approved,
        admin_reply=review.admin_reply,
        created_at=review.created_at,
    )


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_review(review_id: UUID, context: SupportCsrf, db: Database) -> None:
    review = db.scalar(select(Review).where(Review.id == review_id))
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    _log_admin(db, context.user.id, "review.delete", "review", str(review.id))
    db.delete(review)
    db.commit()


# --- Homepage Management CMS ---

@router.get("/homepage", response_model=list[HomepageBlockRead])
def admin_list_homepage_blocks(_: AdminUser, db: Database) -> list[HomepageBlockRead]:
    rows = db.scalars(select(HomepageBlock).order_by(HomepageBlock.display_order, HomepageBlock.section_key))
    return [HomepageBlockRead.model_validate(r) for r in rows]


@router.put("/homepage/{section_key}", response_model=HomepageBlockRead)
def admin_upsert_homepage_block(
    section_key: str, data: HomepageBlockInput, context: ProductCsrf, db: Database
) -> HomepageBlockRead:
    key = section_key.strip().lower()
    block = db.scalar(select(HomepageBlock).where(HomepageBlock.section_key == key))
    if not block:
        block = HomepageBlock(section_key=key, title=data.title)
        db.add(block)
    block.eyebrow = data.eyebrow
    block.title = data.title
    block.subtitle = data.subtitle
    block.cta_label = data.cta_label
    block.cta_url = data.cta_url
    block.media_url = data.media_url
    block.media_type = data.media_type
    block.display_order = data.display_order
    block.is_published = data.is_published
    _log_admin(db, context.user.id, "homepage.update", "homepage_block", key)
    db.commit()
    db.refresh(block)
    catalog_cache.invalidate_catalog()
    return HomepageBlockRead.model_validate(block)


@router.delete("/homepage/{section_key}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_homepage_block(section_key: str, context: ProductCsrf, db: Database) -> None:
    block = db.scalar(select(HomepageBlock).where(HomepageBlock.section_key == section_key))
    if not block:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Homepage block not found")
    _log_admin(db, context.user.id, "homepage.delete", "homepage_block", section_key)
    db.delete(block)
    db.commit()
    catalog_cache.invalidate_catalog()


# --- Notifications Centre ---

@router.get("/notifications")
def admin_list_notifications(_: AdminUser, db: Database, limit: int = Query(default=50, ge=1, le=200)) -> dict:
    rows = list(
        db.scalars(select(AdminNotification).order_by(AdminNotification.created_at.desc()).limit(limit))
    )
    unread = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread,
        "items": [AdminNotificationRead.model_validate(r).model_dump() for r in rows],
    }


@router.post("/notifications/{notification_id}/read", response_model=AdminNotificationRead)
def admin_mark_notification_read(
    notification_id: UUID, _: StaffCsrf, db: Database
) -> AdminNotificationRead:
    notif = db.scalar(select(AdminNotification).where(AdminNotification.id == notification_id))
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return AdminNotificationRead.model_validate(notif)


@router.post("/notifications/read-all")
def admin_mark_all_notifications_read(_: StaffCsrf, db: Database) -> dict:
    unread = list(db.scalars(select(AdminNotification).where(AdminNotification.is_read.is_(False))))
    for n in unread:
        n.is_read = True
    db.commit()
    return {"marked_read": len(unread)}


# --- Reports & CSV Exports ---

def _build_report_rows(db: Database, report_type: str, start_dt: datetime, end_dt: datetime) -> tuple[list[str], list[list]]:
    if report_type == "inventory":
        rows = list(
            db.scalars(
                select(Inventory).options(selectinload(Inventory.variant).selectinload(ProductVariant.product))
            )
        )
        headers = ["SKU", "Product", "Size", "Colour", "On Hand", "Reserved", "Available", "Low Stock Threshold"]
        data = [
            [
                inv.variant.sku,
                inv.variant.product.name,
                inv.variant.size,
                inv.variant.colour,
                inv.quantity,
                inv.reserved_quantity,
                max(0, inv.quantity - inv.reserved_quantity),
                inv.low_stock_threshold,
            ]
            for inv in rows
        ]
        return headers, data

    if report_type == "coupons":
        coupons = list(db.scalars(select(Coupon).order_by(Coupon.created_at.desc())))
        headers = ["Code", "Type", "Value", "Usage Count", "Usage Limit", "Active", "Expires At"]
        data = [
            [c.code, c.discount_type, float(c.discount_value), c.usage_count, c.usage_limit or "Unlimited", c.is_active, c.expires_at.isoformat()]
            for c in coupons
        ]
        return headers, data

    if report_type == "refunds":
        refunds = list(db.scalars(select(Refund).order_by(Refund.created_at.desc())))
        headers = ["Refund ID", "Payment ID", "Amount", "Reason", "Status", "Created At"]
        data = [
            [str(r.id), str(r.payment_id), float(r.amount), r.reason, r.status, r.created_at.isoformat()]
            for r in refunds
            if start_dt <= _utc(r.created_at) <= end_dt
        ]
        return headers, data

    users_map = {u.id: u for u in db.scalars(select(User)).all()}
    orders = [
        o
        for o in db.scalars(select(Order).order_by(Order.created_at.desc())).all()
        if start_dt <= _utc(o.created_at) <= end_dt
    ]
    headers = ["Order Number", "Customer", "Email", "Status", "Payment Method", "Payment Status", "Subtotal", "Discount", "Tax", "Shipping", "Grand Total", "Date"]
    data = [
        [
            o.order_number,
            users_map[o.user_id].full_name if o.user_id in users_map else "",
            users_map[o.user_id].email if o.user_id in users_map else "",
            o.status,
            o.payment_method,
            o.payment_status,
            float(o.subtotal),
            float(o.discount_total),
            float(o.tax_total),
            float(o.shipping_total),
            float(o.grand_total),
            o.created_at.isoformat(),
        ]
        for o in orders
    ]
    return headers, data


@router.get("/reports")
def admin_get_report(
    _: AdminUser,
    db: Database,
    report_type: str = Query(default="sales"),
    period: str = Query(default="30d"),
) -> dict:
    start_dt, end_dt = _period_bounds(period)
    headers, rows = _build_report_rows(db, report_type, start_dt, end_dt)
    return {
        "report_type": report_type,
        "period": period,
        "columns": headers,
        "rows": rows,
        "total_rows": len(rows),
    }


@router.get("/reports/export")
def admin_export_report_csv(
    _: AdminUser,
    db: Database,
    report_type: str = Query(default="sales"),
    period: str = Query(default="30d"),
) -> StreamingResponse:
    start_dt, end_dt = _period_bounds(period)
    headers, rows = _build_report_rows(db, report_type, start_dt, end_dt)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=vael-{report_type}-report.csv"},
    )


# --- Staff & Role Management ---

@router.get("/staff", response_model=list[UserRead])
def admin_list_staff(_: SuperAdminUser, db: Database) -> list[UserRead]:
    users = list(db.scalars(select(User).options(selectinload(User.roles)).order_by(User.created_at.desc())).unique())
    staff = [u for u in users if {r.name for r in u.roles} & STAFF_ROLES]
    return [UserRead(**user_payload(u)) for u in staff]


@router.post("/staff", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def admin_create_staff(data: StaffCreateRequest, context: SuperAdminCsrf, db: Database) -> UserRead:
    email = data.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    requested_roles = {r.strip() for r in data.roles}
    invalid = requested_roles - STAFF_ROLES
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid staff roles: {', '.join(sorted(invalid))}",
        )
    role_rows = list(db.scalars(select(Role).where(Role.name.in_(requested_roles))))
    if not role_rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requested roles are not seeded")
    staff_user = User(
        email=email,
        full_name=data.full_name.strip(),
        phone=data.phone.strip(),
        password_hash=hash_password(data.password),
        is_active=True,
        is_verified=True,
        roles=role_rows,
    )
    db.add(staff_user)
    db.flush()
    _log_admin(
        db,
        context.user.id,
        "staff.create",
        "user",
        str(staff_user.id),
        {"email": email, "roles": sorted(requested_roles)},
    )
    db.commit()
    refreshed = db.scalar(select(User).options(selectinload(User.roles)).where(User.id == staff_user.id))
    assert refreshed is not None
    return UserRead(**user_payload(refreshed))


@router.patch("/staff/{user_id}/roles", response_model=UserRead)
def admin_update_staff_roles(
    user_id: UUID, data: StaffRolesUpdateRequest, context: SuperAdminCsrf, db: Database
) -> UserRead:
    user = db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff member not found")
    requested_roles = {r.strip() for r in data.roles}
    invalid = requested_roles - (STAFF_ROLES | {"customer"})
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid roles: {', '.join(sorted(invalid))}",
        )
    role_rows = list(db.scalars(select(Role).where(Role.name.in_(requested_roles))))
    user.roles = role_rows
    _log_admin(db, context.user.id, "staff.roles_update", "user", str(user.id), {"roles": sorted(requested_roles)})
    db.commit()
    refreshed = db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user.id))
    assert refreshed is not None
    return UserRead(**user_payload(refreshed))


# --- Store Settings & Masked Integration Status ---

@router.get("/settings")
def admin_get_settings(_: AdminUser, db: Database) -> dict:
    rows = list(db.scalars(select(StoreSetting).order_by(StoreSetting.category, StoreSetting.key)))
    return {
        "settings": [StoreSettingRead.model_validate(r).model_dump() for r in rows],
        "integrations": {
            "razorpay_configured": bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET),
            "cloudinary_configured": bool(settings.CLOUDINARY_CLOUD_NAME and settings.CLOUDINARY_API_KEY and settings.CLOUDINARY_API_SECRET),
            "resend_configured": bool(settings.RESEND_API_KEY),
            "shiprocket_configured": bool(settings.SHIPROCKET_EMAIL and settings.SHIPROCKET_PASSWORD),
            "google_maps_configured": bool(settings.GOOGLE_MAPS_API_KEY),
            "redis_configured": bool(settings.REDIS_URL),
        },
    }


@router.put("/settings/{key}", response_model=StoreSettingRead)
def admin_upsert_setting(
    key: str, data: StoreSettingUpdate, context: SuperAdminCsrf, db: Database
) -> StoreSettingRead:
    clean_key = key.strip().lower()
    row = db.scalar(select(StoreSetting).where(StoreSetting.key == clean_key))
    if not row:
        row = StoreSetting(
            key=clean_key,
            value=data.value,
            category=data.category or "general",
            description=data.description,
            updated_by_id=context.user.id,
        )
        db.add(row)
    else:
        row.value = data.value
        if data.category:
            row.category = data.category
        if data.description is not None:
            row.description = data.description
        row.updated_by_id = context.user.id
    _log_admin(db, context.user.id, "settings.update", "store_setting", clean_key, {"value": data.value})
    db.commit()
    db.refresh(row)
    return StoreSettingRead.model_validate(row)


# --- Operational Observability & Runtime Policies ---


class RateLimitPolicyUpdate(BaseModel):
    limit: int = Field(ge=1, le=10000)
    window_seconds: int = Field(ge=5, le=86400)


@router.get("/metrics")
def admin_operational_metrics(_: AdminUser, db: Database) -> dict:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "metrics": metrics.snapshot(),
        "dependencies": {
            "postgres": "connected" if db_ok else "error",
            "redis": check_redis_health(),
        },
        "circuits": circuits.all_snapshots(),
        "rate_limit_policies": {
            name: {
                "limit": rate_limiter.get_policy(policy).limit,
                "window_seconds": rate_limiter.get_policy(policy).window_seconds,
                "algorithm": rate_limiter.get_policy(policy).algorithm,
            }
            for name, policy in DEFAULT_POLICIES.items()
        },
    }


@router.get("/metrics/prometheus", response_class=PlainTextResponse)
def admin_prometheus_metrics(_: AdminUser, db: Database) -> PlainTextResponse:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    redis_status = check_redis_health()
    body = metrics.render_prometheus(
        circuits.all_snapshots(),
        redis_ok=redis_status.get("status") == "connected",
        db_ok=db_ok,
    )
    return PlainTextResponse(content=body, media_type="text/plain; version=0.0.4")


@router.put("/rate-limits/{policy_name}")
def admin_update_rate_limit_policy(
    policy_name: str,
    data: RateLimitPolicyUpdate,
    context: SuperAdminCsrf,
    db: Database,
) -> dict:
    base = DEFAULT_POLICIES.get(policy_name)
    if not base:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown rate-limit policy")
    updated = RateLimitPolicy(
        name=policy_name,
        limit=data.limit,
        window_seconds=data.window_seconds,
        algorithm=base.algorithm,
    )
    rate_limiter.set_policy_override(updated)
    _log_admin(
        db,
        context.user.id,
        "rate_limit.update",
        "policy",
        policy_name,
        {"limit": data.limit, "window_seconds": data.window_seconds},
    )
    db.commit()
    return {
        "policy": updated.name,
        "limit": updated.limit,
        "window_seconds": updated.window_seconds,
        "algorithm": updated.algorithm,
    }
