from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import CsrfUser, CurrentUser
from app.database.session import get_db
from app.models.commerce import Address, Order, Payment, Refund
from app.schemas.auth import AddressCreate, AddressRead, ProfileUpdate, UserRead
from app.schemas.commerce import OrderRead, PaymentRead, RefundRead, RefundRequestCreate
from app.services.auth import AuthService, user_payload
from app.services.commerce import OrderService

router = APIRouter(prefix="/account", tags=["account"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/profile", response_model=UserRead)
def get_profile(context: CurrentUser) -> UserRead:
    return UserRead(**user_payload(context.user))


@router.put("/profile", response_model=UserRead)
def update_profile(data: ProfileUpdate, context: CsrfUser, db: Database) -> UserRead:
    context.user.full_name = data.full_name.strip()
    context.user.phone = data.phone
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="That mobile number is already in use"
        ) from None
    return UserRead(**user_payload(AuthService(db).get_user(context.user.id)))


@router.get("/addresses", response_model=list[AddressRead])
def list_addresses(context: CurrentUser, db: Database) -> list[AddressRead]:
    addresses = db.scalars(
        select(Address).where(Address.user_id == context.user.id).order_by(Address.is_default.desc())
    )
    return [AddressRead.model_validate(item) for item in addresses]


@router.post("/addresses", response_model=AddressRead, status_code=status.HTTP_201_CREATED)
def add_address(data: AddressCreate, context: CsrfUser, db: Database) -> AddressRead:
    if data.is_default:
        db.execute(update(Address).where(Address.user_id == context.user.id).values(is_default=False))
    address = Address(user_id=context.user.id, **data.model_dump())
    db.add(address)
    db.commit()
    db.refresh(address)
    return AddressRead.model_validate(address)


@router.put("/addresses/{address_id}", response_model=AddressRead)
def edit_address(address_id: UUID, data: AddressCreate, context: CsrfUser, db: Database) -> AddressRead:
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == context.user.id))
    if not address:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    if data.is_default:
        db.execute(
            update(Address)
            .where(Address.user_id == context.user.id, Address.id != address.id)
            .values(is_default=False)
        )
    for key, value in data.model_dump().items():
        setattr(address, key, value)
    db.commit()
    db.refresh(address)
    return AddressRead.model_validate(address)


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_address(address_id: UUID, context: CsrfUser, db: Database) -> Response:
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == context.user.id))
    if not address:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    db.delete(address)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This address is referenced by an existing order and cannot be deleted.",
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/orders", response_model=list[OrderRead])
def list_account_orders(context: CurrentUser, db: Database) -> list[OrderRead]:
    return OrderService(db).list_orders(context.user)


@router.get("/orders/{order_number}", response_model=OrderRead)
def get_account_order(order_number: str, context: CurrentUser, db: Database) -> OrderRead:
    return OrderService(db).get_order(context.user, order_number)


@router.post("/orders/{order_number}/cancel", response_model=OrderRead)
def cancel_account_order(order_number: str, context: CsrfUser, db: Database) -> OrderRead:
    return OrderService(db).cancel_order(context.user, order_number)


@router.post("/orders/{order_number}/return", response_model=OrderRead)
def return_account_order(order_number: str, context: CsrfUser, db: Database) -> OrderRead:
    return OrderService(db).request_return(context.user, order_number)


@router.post("/orders/{order_number}/refund-request", response_model=RefundRead, status_code=status.HTTP_201_CREATED)
def request_order_refund(
    order_number: str, data: RefundRequestCreate, context: CsrfUser, db: Database
) -> RefundRead:
    return OrderService(db).request_refund(context.user, order_number, data.reason, data.amount)


@router.get("/refunds", response_model=list[RefundRead])
def list_account_refunds(context: CurrentUser, db: Database) -> list[RefundRead]:
    refunds = db.scalars(
        select(Refund)
        .join(Payment, Refund.payment_id == Payment.id)
        .join(Order, Payment.order_id == Order.id)
        .where(Order.user_id == context.user.id)
        .order_by(Refund.created_at.desc())
    )
    return [RefundRead.model_validate(r) for r in refunds]


@router.get("/payments", response_model=list[PaymentRead])
def list_account_payments(context: CurrentUser, db: Database) -> list[PaymentRead]:
    payments = db.scalars(
        select(Payment)
        .join(Order, Payment.order_id == Order.id)
        .where(Order.user_id == context.user.id)
        .order_by(Payment.created_at.desc())
    )
    return [PaymentRead.model_validate(p) for p in payments]
