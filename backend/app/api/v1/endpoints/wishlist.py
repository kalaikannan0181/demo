from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import CsrfUser, CurrentUser
from app.database.session import get_db
from app.models.catalog import Product
from app.schemas.commerce import CartRead, WishlistAddRequest, WishlistMoveToCartRequest, WishlistRead
from app.services.commerce import CartService, WishlistService

router = APIRouter(prefix="/wishlist", tags=["wishlist"])
Database = Annotated[Session, Depends(get_db)]


@router.get("", response_model=WishlistRead)
def get_wishlist(context: CurrentUser, db: Database) -> WishlistRead:
    service = WishlistService(db)
    wishlist = service.get_or_create(context.user)
    return service.serialize(wishlist)


@router.post("", response_model=WishlistRead)
def add_to_wishlist(data: WishlistAddRequest, context: CsrfUser, db: Database) -> WishlistRead:
    return WishlistService(db).add_product(
        context.user, product_id=data.product_id, product_slug=data.product_slug
    )


@router.delete("/{product_id}", response_model=WishlistRead)
def remove_from_wishlist(product_id: str, context: CsrfUser, db: Database) -> WishlistRead:
    return WishlistService(db).remove_product(context.user, product_id)


@router.post("/{product_id}/move-to-cart", response_model=CartRead)
def move_wishlist_to_cart(
    product_id: str,
    context: CsrfUser,
    db: Database,
    data: WishlistMoveToCartRequest | None = None,
) -> CartRead:
    product = db.scalar(
        select(Product)
        .options(selectinload(Product.variants))
        .where((Product.slug == product_id) | (Product.id == product_id if len(product_id) == 36 else False))
    )
    if not product or not product.variants:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saree not found")
    variant_id = data.variant_id if data and data.variant_id else product.variants[0].id
    cart_service = CartService(db)
    cart = cart_service.get_cart(user=context.user, create=True)
    assert cart is not None
    updated_cart = cart_service.add_item(cart, variant_id, 1)
    WishlistService(db).remove_product(context.user, str(product.id))
    return updated_cart
