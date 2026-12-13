import secrets
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import CsrfUser, CurrentUser
from app.api.v1.endpoints.payments import verify_and_confirm_gateway_payment
from app.database.session import get_db
from app.integrations.resend import (
    order_confirmation_html,
    payment_failed_html,
    send_transactional_email,
)
from app.schemas.commerce import (
    CheckoutPreviewRequest,
    CheckoutPreviewResponse,
    CheckoutRequest,
    CouponValidateRequest,
    CouponValidateResponse,
    OrderRead,
    PaymentVerifyRequest,
)
from app.services.commerce import OrderService
from app.websocket.orders import ws_manager

router = APIRouter(tags=["orders"])
Database = Annotated[Session, Depends(get_db)]


@router.post("/coupons/validate", response_model=CouponValidateResponse, tags=["coupons"])
@router.post("/orders/coupons/validate", response_model=CouponValidateResponse, tags=["coupons"])
def validate_coupon(data: CouponValidateRequest, db: Database) -> CouponValidateResponse:
    return OrderService(db).validate_coupon(data.code, data.subtotal)


@router.post("/checkout/preview", response_model=CheckoutPreviewResponse, tags=["checkout"])
def checkout_preview(
    data: CheckoutPreviewRequest, context: CurrentUser, db: Database
) -> CheckoutPreviewResponse:
    return OrderService(db).preview_checkout(context.user, data.coupon_code)


class PaymentFailRequest(BaseModel):
    reason: str = "Payment failed or cancelled by customer"


@router.post("/checkout", response_model=OrderRead, status_code=status.HTTP_201_CREATED, tags=["checkout"])
@router.post("/orders/checkout", response_model=OrderRead, status_code=status.HTTP_201_CREATED, tags=["checkout"])
async def checkout(
    data: CheckoutRequest,
    context: CsrfUser,
    db: Database,
    background_tasks: BackgroundTasks,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> OrderRead:
    key = idempotency_key or data.idempotency_key or f"chk_{secrets.token_hex(12)}"
    service = OrderService(db)
    order = service.checkout(context.user, data, key)
    if data.payment_method == "cod":
        background_tasks.add_task(
            send_transactional_email,
            to=context.user.email,
            subject=f"Order Confirmed (COD) — {order.order_number}",
            html=order_confirmation_html(
                full_name=context.user.full_name,
                order_number=order.order_number,
                grand_total=str(order.grand_total),
            ),
        )
        ws_payload = service.build_admin_order_event(order, "admin.new_order")
    else:
        ws_payload = {"type": "order.created", "order_number": order.order_number, "status": order.status}
    await ws_manager.notify_order_update(context.user.id, ws_payload)
    return order


@router.post("/orders/{order_number}/pay/verify", response_model=OrderRead)
async def verify_payment(
    order_number: str,
    data: PaymentVerifyRequest,
    context: CsrfUser,
    db: Database,
    background_tasks: BackgroundTasks,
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


@router.post("/orders/{order_number}/pay/fail", response_model=OrderRead)
async def fail_payment(
    order_number: str,
    data: PaymentFailRequest,
    context: CsrfUser,
    db: Database,
    background_tasks: BackgroundTasks,
) -> OrderRead:
    failed = OrderService(db).mark_payment_failed(context.user, order_number, data.reason)
    background_tasks.add_task(
        send_transactional_email,
        to=context.user.email,
        subject=f"Payment Failed — {failed.order_number}",
        html=payment_failed_html(
            full_name=context.user.full_name,
            order_number=failed.order_number,
            reason=data.reason,
        ),
    )
    await ws_manager.notify_order_update(
        context.user.id,
        {"type": "order.payment_failed", "order_number": failed.order_number, "status": failed.status},
    )
    return failed


@router.post("/orders/{order_number}/cancel", response_model=OrderRead)
async def cancel_order(order_number: str, context: CsrfUser, db: Database) -> OrderRead:
    cancelled = OrderService(db).cancel_order(context.user, order_number)
    await ws_manager.notify_order_update(
        context.user.id,
        {"type": "order.cancelled", "order_number": cancelled.order_number, "status": cancelled.status},
    )
    return cancelled


@router.get("/orders", response_model=list[OrderRead])
def list_orders(context: CurrentUser, db: Database) -> list[OrderRead]:
    return OrderService(db).list_orders(context.user)


@router.get("/orders/{order_number}", response_model=OrderRead)
def get_order(order_number: str, context: CurrentUser, db: Database) -> OrderRead:
    return OrderService(db).get_order(context.user, order_number)
