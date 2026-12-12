from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response, status
from sqlalchemy.orm import Session
from uuid import UUID

from app.api.dependencies import CsrfUser, OptionalUser
from app.core.config import settings
from app.core.security import digest_secret
from app.database.session import get_db
from app.schemas.commerce import CartItemAdd, CartItemUpdate, CartMergeRequest, CartRead
from app.services.commerce import CartService

router = APIRouter(prefix="/cart", tags=["cart"])
Database = Annotated[Session, Depends(get_db)]
GUEST_COOKIE = "vael_guest_cart"


def _verify_auth_csrf_if_logged_in(
    user_context: OptionalUser,
    csrf_cookie: Annotated[str | None, Cookie(alias="vael_csrf")] = None,
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> None:
    if not user_context:
        return
    if (
        not csrf_header
        or not csrf_cookie
        or csrf_header != csrf_cookie
        or digest_secret(csrf_header) != user_context.session.csrf_token_hash
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")


def _set_guest_cookie(response: Response, guest_token: str | None) -> None:
    if guest_token:
        response.set_cookie(
            GUEST_COOKIE,
            guest_token,
            httponly=True,
            max_age=30 * 86400,
            path="/",
            secure=settings.secure_cookies,
            samesite="lax",
        )


@router.get("", response_model=CartRead)
def get_cart(
    response: Response,
    db: Database,
    user_context: OptionalUser,
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE)] = None,
) -> CartRead:
    service = CartService(db)
    cart = service.get_cart(
        user=user_context.user if user_context else None,
        guest_token=guest_token,
        create=True,
    )
    assert cart is not None
    if not user_context:
        _set_guest_cookie(response, cart.guest_token)
    return service.serialize(cart)


@router.post("/items", response_model=CartRead)
def add_cart_item(
    data: CartItemAdd,
    response: Response,
    db: Database,
    user_context: OptionalUser,
    _: Annotated[None, Depends(_verify_auth_csrf_if_logged_in)],
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE)] = None,
) -> CartRead:
    service = CartService(db)
    cart = service.get_cart(
        user=user_context.user if user_context else None,
        guest_token=guest_token,
        create=True,
    )
    assert cart is not None
    if not user_context:
        _set_guest_cookie(response, cart.guest_token)
    return service.add_item(cart, data.variant_id, data.quantity)


@router.patch("/items/{item_id}", response_model=CartRead)
def update_cart_item(
    item_id: UUID,
    data: CartItemUpdate,
    db: Database,
    user_context: OptionalUser,
    _: Annotated[None, Depends(_verify_auth_csrf_if_logged_in)],
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE)] = None,
) -> CartRead:
    service = CartService(db)
    cart = service.get_cart(
        user=user_context.user if user_context else None,
        guest_token=guest_token,
        create=False,
    )
    if not cart:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found")
    return service.update_item(cart, item_id, data.quantity)


@router.delete("/items/{item_id}", response_model=CartRead)
def remove_cart_item(
    item_id: UUID,
    db: Database,
    user_context: OptionalUser,
    _: Annotated[None, Depends(_verify_auth_csrf_if_logged_in)],
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE)] = None,
) -> CartRead:
    service = CartService(db)
    cart = service.get_cart(
        user=user_context.user if user_context else None,
        guest_token=guest_token,
        create=False,
    )
    if not cart:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found")
    return service.remove_item(cart, item_id)


@router.delete("", response_model=CartRead)
def clear_cart(
    db: Database,
    user_context: OptionalUser,
    _: Annotated[None, Depends(_verify_auth_csrf_if_logged_in)],
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE)] = None,
) -> CartRead:
    service = CartService(db)
    cart = service.get_cart(
        user=user_context.user if user_context else None,
        guest_token=guest_token,
        create=False,
    )
    if not cart:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found")
    return service.clear(cart)


@router.post("/merge", response_model=CartRead)
def merge_cart(
    data: CartMergeRequest,
    response: Response,
    context: CsrfUser,
    db: Database,
    guest_token: Annotated[str | None, Cookie(alias=GUEST_COOKIE)] = None,
) -> CartRead:
    service = CartService(db)
    merged = service.merge_guest_into_user(
        context.user,
        guest_token,
        [(item.variant_id, item.quantity) for item in data.items],
    )
    response.delete_cookie(GUEST_COOKIE, path="/")
    return merged
