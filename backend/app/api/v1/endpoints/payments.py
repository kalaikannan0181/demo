from datetime import UTC, datetime
from decimal import Decimal
import hashlib
import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import CsrfUser, CurrentUser
from app.core.config import settings
from app.database.session import get_db
from app.integrations.google_maps import autocomplete_address
from app.integrations.razorpay import (
    create_razorpay_order,
    is_razorpay_configured,
    verify_checkout_signature,
    verify_webhook_signature,
)
from app.integrations.resend import order_confirmation_html, send_transactional_email
from app.integrations.shiprocket import check_pincode_serviceability
from app.models.commerce import AdminNotification, Order, Payment, PaymentWebhookEvent
from app.schemas.commerce import OrderRead, PaymentRead, PaymentVerifyRequest
from app.services.commerce import OrderService
from app.websocket.orders import ws_manager

router = APIRouter(tags=["payments"])
Database = Annotated[Session, Depends(get_db)]


class RazorpayCreateOrderRequest(BaseModel):
    order_number: str


class ServiceabilityRequest(BaseModel):
    postal_code: str
    subtotal: Decimal = Decimal("0.00")


@router.post("/payments/razorpay/create-order")
def create_gateway_order(
    data: RazorpayCreateOrderRequest, context: CsrfUser, db: Database
) -> dict:
    order = db.scalar(
        OrderService._order_query().where(
            Order.order_number == data.order_number, Order.user_id == context.user.id
        )
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    amount_paise = int(order.grand_total * 100)
    rzp_order = create_razorpay_order(amount_paise, order.order_number)
    payment = order.payments[0] if order.payments else None
    if payment:
        payment.provider_order_id = rzp_order["id"]
        db.commit()
    return {
        "order_number": order.order_number,
        "razorpay_order_id": rzp_order["id"],
        "amount": amount_paise,
        "currency": "INR",
        "key_id": settings.RAZORPAY_KEY_ID or "rzp_test_local",
        "mode": rzp_order.get("mode", "test_simulation"),
    }


@router.post("/payments/razorpay/verify", response_model=OrderRead)
async def verify_gateway_payment(
    data: PaymentVerifyRequest,
    order_number: str = Query(...),
    context: CsrfUser = ...,
    db: Database = ...,
    background_tasks: BackgroundTasks = ...,
) -> OrderRead:
    order = db.scalar(
        OrderService._order_query().where(
            Order.order_number == order_number, Order.user_id == context.user.id
        )
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    service = OrderService(db)

    if is_razorpay_configured():
        if not (data.provider_order_id and data.provider_payment_id and data.provider_signature):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Razorpay signature parameters"
            )
        if not verify_checkout_signature(
            data.provider_order_id, data.provider_payment_id, data.provider_signature
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Razorpay payment signature"
            )

    updated = service.verify_payment(
        context.user,
        order_number,
        data.provider_payment_id,
        provider_order_id=data.provider_order_id,
    )
    background_tasks.add_task(
        send_transactional_email,
        to=context.user.email,
        subject=f"Order Confirmed — {updated.order_number}",
        html=order_confirmation_html(
            full_name=context.user.full_name,
            order_number=updated.order_number,
            grand_total=str(updated.grand_total),
        ),
    )
    await ws_manager.notify_order_update(
        context.user.id,
        service.build_admin_order_event(updated, "admin.new_order"),
    )
    return updated


@router.post("/payments/razorpay/webhook")
async def razorpay_webhook(
    request: Request,
    db: Database,
    signature: Annotated[str | None, Header(alias="X-Razorpay-Signature")] = None,
    event_id: Annotated[str | None, Header(alias="X-Razorpay-Event-Id")] = None,
) -> dict:
    raw_body = await request.body()
    if settings.RAZORPAY_WEBHOOK_SECRET:
        if not signature or not verify_webhook_signature(raw_body, signature):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid webhook signature")

    payload = json.loads(raw_body.decode("utf-8") or "{}")
    event_type = payload.get("event", "")
    payload_hash = hashlib.sha256(raw_body).hexdigest()
    dedupe_id = event_id or f"{event_type}:{payload_hash}"

    if db.scalar(select(PaymentWebhookEvent).where(PaymentWebhookEvent.event_id == dedupe_id)):
        return {"status": "duplicate_ignored", "event_id": dedupe_id}

    db.add(
        PaymentWebhookEvent(
            provider="razorpay",
            event_id=dedupe_id,
            event_type=event_type,
            payload_hash=payload_hash,
            processed_at=datetime.now(UTC),
        )
    )

    entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    provider_order_id = entity.get("order_id")
    provider_payment_id = entity.get("id")

    if provider_order_id:
        payment = db.scalar(select(Payment).where(Payment.provider_order_id == provider_order_id))
        if payment:
            order = db.scalar(OrderService._order_query().where(Order.id == payment.order_id))
            if order and event_type in {"payment.captured", "order.paid"}:
                svc = OrderService(db)
                svc.mark_order_paid(
                    order,
                    provider_payment_id=provider_payment_id or f"pay_wh_{dedupe_id[:12]}",
                    provider_order_id=provider_order_id,
                )
                refreshed_order = db.scalar(OrderService._order_query().where(Order.id == order.id))
                if refreshed_order:
                    await ws_manager.notify_order_update(
                        order.user_id,
                        svc.build_admin_order_event(svc.serialize_order(refreshed_order), "admin.new_order"),
                    )
            elif order and event_type == "payment.failed":
                payment.status = "failed"
                payment.failure_reason = entity.get("error_description", "Payment failed")
                order.payment_status = "failed"
                db.add(
                    AdminNotification(
                        category="payment",
                        title=f"Payment failed · {order.order_number}",
                        message=f"Gateway failure for ₹{order.grand_total}: {payment.failure_reason}",
                        resource_id=order.order_number,
                    )
                )
                db.commit()
    else:
        db.commit()
    return {"status": "processed", "event_id": dedupe_id}


@router.get("/payments/{payment_id}", response_model=PaymentRead)
def get_payment(payment_id: UUID, context: CurrentUser, db: Database) -> PaymentRead:
    payment = db.scalar(select(Payment).where(Payment.id == payment_id))
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    order = db.scalar(select(Order).where(Order.id == payment.order_id))
    is_admin = "admin" in {r.name for r in context.user.roles}
    if not order or (order.user_id != context.user.id and not is_admin):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return PaymentRead.model_validate(payment)


@router.post("/shipping/serviceability", tags=["shipments"])
def shipping_serviceability(data: ServiceabilityRequest) -> dict:
    return check_pincode_serviceability(data.postal_code, data.subtotal)


@router.get("/locations/autocomplete", tags=["account"])
def location_autocomplete(query: str = Query(min_length=2, max_length=160)) -> dict:
    return autocomplete_address(query)
