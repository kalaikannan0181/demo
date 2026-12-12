from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import CsrfUser
from app.database.session import get_db
from app.models.catalog import Product
from app.models.commerce import Order, OrderItem, Review
from app.schemas.commerce import ProductReviewsSummary, ReviewCreate, ReviewRead

router = APIRouter(prefix="/products", tags=["reviews"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/{slug}/reviews", response_model=ProductReviewsSummary)
def list_product_reviews(slug: str, db: Database) -> ProductReviewsSummary:
    product = db.scalar(select(Product).where(Product.slug == slug, Product.status == "active"))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    reviews = list(
        db.scalars(
            select(Review)
            .options(selectinload(Review.user))
            .where(Review.product_id == product.id, Review.is_approved.is_(True))
            .order_by(Review.created_at.desc())
        )
    )
    avg = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else 0.0
    return ProductReviewsSummary(
        product_slug=slug,
        average_rating=avg,
        total_reviews=len(reviews),
        reviews=[
            ReviewRead(
                id=r.id,
                author_name=r.user.full_name,
                rating=r.rating,
                title=r.title,
                body=r.body,
                is_verified_purchase=r.is_verified_purchase,
                created_at=r.created_at,
            )
            for r in reviews
        ],
    )


@router.post("/{slug}/reviews", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
def create_product_review(
    slug: str, data: ReviewCreate, context: CsrfUser, db: Database
) -> ReviewRead:
    product = db.scalar(select(Product).where(Product.slug == slug, Product.status == "active"))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    verified_purchase = bool(
        db.scalar(
            select(OrderItem.id)
            .join(Order, OrderItem.order_id == Order.id)
            .where(
                Order.user_id == context.user.id,
                OrderItem.product_id == product.id,
                Order.status != "cancelled",
            )
        )
    )
    review = Review(
        user_id=context.user.id,
        product_id=product.id,
        rating=data.rating,
        title=data.title.strip() if data.title else None,
        body=data.body.strip(),
        is_verified_purchase=verified_purchase,
        is_approved=True,
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already reviewed this saree",
        ) from None
    db.refresh(review)
    return ReviewRead(
        id=review.id,
        author_name=context.user.full_name,
        rating=review.rating,
        title=review.title,
        body=review.body,
        is_verified_purchase=review.is_verified_purchase,
        created_at=review.created_at,
    )
