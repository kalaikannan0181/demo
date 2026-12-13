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

from app.api.dependencies import STAFF_ROLES, CsrfUser, CurrentUser
from app.core.config import settings
from app.database.session import get_db
from app.integrations.google_maps import autocomplete_address
from app.integrations.razorpay import (
    create_razorpay_order,
    fetch_razorpay_payment,
    is_razorpay_configured,
    verify_checkout_signature,
    verify_webhook_signature,
)
from app.integrations.resend import (
    order_confirmation_html,
    payment_failed_html,
    refund_update_html,
    send_transactional_email,
)
from app.integrations.shiprocket import check_pincode_serviceability
from app.models.commerce import AdminNotification, Order, Payment, PaymentWebhookEvent, Refund
from app.models.identity import User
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
    if order.status == "cancelled" or order.payment_status == "paid":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order is no longer eligible for payment initialization",
        )
    if order.payment_method == "cod":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cash on delivery orders do not require online payment",
        )
    amount_paise = int(order.grand_total * 100)
    payment = order.payments[0] if order.payments else None
    if payment and payment.provider_order_id:
        mode = "live_api" if is_razorpay_configured() else "test_simulation"
        return {
            "order_number": order.order_number,
            "razorpay_order_id": payment.provider_order_id,
            "amount": amount_paise,
            "currency": "INR",
            "key_id": settings.RAZORPAY_KEY_ID or "rzp_test_local",
            "mode": mode,
        }
    try:
        rzp_order = create_razorpay_order(amount_paise, order.order_number)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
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


def verify_and_confirm_gateway_payment(
    db: Session,
    user: User,
    order_number: str,
    data: PaymentVerifyRequest,
) -> OrderRead:
    order = db.scalar(
        OrderService._order_query().where(
            Order.order_number == order_number, Order.user_id == user.id
        )
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    service = OrderService(db)
    if order.payment_status == "paid":
        return service.serialize_order(order)
    if order.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order has been cancelled")
    if order.payment_method == "cod":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cash on delivery orders cannot be confirmed via online payment verification",
        )

    payment = order.payments[0] if order.payments else None
    configured = is_razorpay_configured()
    if settings.APP_ENV == "production" and not configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payment gateway credentials are not configured",
        )

    if configured:
        if not (data.provider_order_id and data.provider_payment_id and data.provider_signature):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Razorpay signature parameters"
            )
        if payment and payment.provider_order_id and payment.provider_order_id != data.provider_order_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Razorpay order ID mismatch"
            )
        if not verify_checkout_signature(
            data.provider_order_id, data.provider_payment_id, data.provider_signature
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Razorpay payment signature"
            )
        try:
            rzp_payment = fetch_razorpay_payment(data.provider_payment_id)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to confirm payment status with Razorpay",
            ) from exc
        if rzp_payment.get("order_id") != data.provider_order_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Payment does not belong to order"
            )
        if rzp_payment.get("currency") != "INR" or int(rzp_payment.get("amount", -1)) != int(order.grand_total * 100):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Payment amount or currency mismatch"
            )
        if rzp_payment.get("status") not in {"captured", "authorized"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment not completed on Razorpay (status: {rzp_payment.get('status')})",
            )
    elif data.provider_order_id and payment and payment.provider_order_id and payment.provider_order_id != data.provider_order_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Razorpay order ID mismatch"
        )

    return service.verify_payment(
        user,
        order_number,
        data.provider_payment_id,
        provider_order_id=data.provider_order_id,
    )


@router.post("/payments/razorpay/verify", response_model=OrderRead)
async def verify_gateway_payment(
    data: PaymentVerifyRequest,
    order_number: str = Query(...),
    context: CsrfUser = ...,
    db: Database = ...,
    background_tasks: BackgroundTasks = ...,
) -> OrderRead:
    service = OrderService(db)
    updated = verify_and_confirm_gateway_payment(db, context.user, order_number, data)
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
    background_tasks: BackgroundTasks,
    signature: Annotated[str | None, Header(alias="X-Razorpay-Signature")] = None,
    event_id: Annotated[str | None, Header(alias="X-Razorpay-Event-Id")] = None,
) -> dict:
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Razorpay webhook secret is not configured",
        )
    raw_body = await request.body()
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
    refund_entity = payload.get("payload", {}).get("refund", {}).get("entity", {})
    provider_refund_id = refund_entity.get("id")

    if provider_refund_id and event_type in {"refund.processed", "refund.failed"}:
        refund = db.scalar(select(Refund).where(Refund.provider_refund_id == provider_refund_id))
        if refund:
            payment = db.scalar(select(Payment).where(Payment.id == refund.payment_id))
            order = (
                db.scalar(OrderService._order_query().where(Order.id == payment.order_id))
                if payment
                else None
            )
            customer = db.scalar(select(User).where(User.id == order.user_id)) if order else None
            if event_type == "refund.processed":
                refund.status = "processed"
                if order:
                    order.payment_status = "refunded"
                    order.status = "refunded"
            else:
                refund.status = "rejected"
                db.add(
                    AdminNotification(
                        category="refund",
                        title=f"Refund failed · {order.order_number if order else refund.id}",
                        message="Razorpay reported refund failure; manual follow-up required.",
                        resource_id=order.order_number if order else str(refund.id),
                    )
                )
            db.commit()
            if customer and order:
                background_tasks.add_task(
                    send_transactional_email,
                    to=customer.email,
                    subject=f"Refund Update — {order.order_number}",
                    html=refund_update_html(
                        full_name=customer.full_name,
                        order_number=order.order_number,
                        amount=str(refund.amount),
                        status=refund.status,
                    ),
                )
    elif provider_order_id:
        payment = db.scalar(select(Payment).where(Payment.provider_order_id == provider_order_id))
        if payment:
            order = db.scalar(OrderService._order_query().where(Order.id == payment.order_id))
            if order and event_type in {"payment.captured", "order.paid"}:
                entity_currency = entity.get("currency")
                entity_amount = entity.get("amount")
                if (entity_currency and entity_currency != "INR") or (
                    entity_amount is not None and int(entity_amount) != int(order.grand_total * 100)
                ):
                    db.commit()
                    return {"status": "amount_mismatch_ignored", "event_id": dedupe_id}
                svc = OrderService(db)
                svc.mark_order_paid(
                    order,
                    provider_payment_id=provider_payment_id or f"pay_wh_{dedupe_id[:12]}",
                    provider_order_id=provider_order_id,
                )
                refreshed_order = db.scalar(OrderService._order_query().where(Order.id == order.id))
                if refreshed_order:
                    customer = db.scalar(select(User).where(User.id == refreshed_order.user_id))
                    if customer:
                        background_tasks.add_task(
                            send_transactional_email,
                            to=customer.email,
                            subject=f"Order Confirmed — {refreshed_order.order_number}",
                            html=order_confirmation_html(
                                full_name=customer.full_name,
                                order_number=refreshed_order.order_number,
                                grand_total=str(refreshed_order.grand_total),
                            ),
                        )
                    await ws_manager.notify_order_update(
                        order.user_id,
                        svc.build_admin_order_event(svc.serialize_order(refreshed_order), "admin.new_order"),
                    )
            elif order and event_type == "payment.failed":
                reason = entity.get("error_description", "Payment failed")
                customer = db.scalar(select(User).where(User.id == order.user_id))
                if customer:
                    OrderService(db).mark_payment_failed(customer, order.order_number, reason)
                    background_tasks.add_task(
                        send_transactional_email,
                        to=customer.email,
                        subject=f"Payment Failed — {order.order_number}",
                        html=payment_failed_html(
                            full_name=customer.full_name,
                            order_number=order.order_number,
                            reason=reason,
                        ),
                    )
                else:
                    db.commit()
            else:
                db.commit()
        else:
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
    is_staff = bool({r.name for r in context.user.roles} & STAFF_ROLES)
    if not order or (order.user_id != context.user.id and not is_staff):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return PaymentRead.model_validate(payment)


@router.post("/shipping/serviceability", tags=["shipments"])
def shipping_serviceability(data: ServiceabilityRequest) -> dict:
    return check_pincode_serviceability(data.postal_code, data.subtotal)


@router.get("/locations/autocomplete", tags=["account"])
def location_autocomplete(query: str = Query(min_length=2, max_length=160)) -> dict:
    return autocomplete_address(query)
