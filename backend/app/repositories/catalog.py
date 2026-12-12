from enum import StrEnum
from math import ceil

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Category, Collection, Product, ProductVariant
from app.models.commerce import Inventory, Review


class ProductSort(StrEnum):
    NEWEST = "newest"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    NAME_ASC = "name_asc"


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_categories(self) -> list[Category]:
        return list(
            self.db.scalars(
                select(Category).where(Category.is_active.is_(True)).order_by(Category.name)
            )
        )

    def get_category_by_slug(self, slug: str) -> Category | None:
        return self.db.scalar(
            select(Category).where(Category.slug == slug, Category.is_active.is_(True))
        )

    def list_collections(self) -> list[Collection]:
        return list(
            self.db.scalars(
                select(Collection).where(Collection.is_active.is_(True)).order_by(Collection.name)
            )
        )

    def get_collection_by_slug(self, slug: str) -> Collection | None:
        return self.db.scalar(
            select(Collection).where(Collection.slug == slug, Collection.is_active.is_(True))
        )

    def get_by_slug(self, slug: str) -> Product | None:
        return self.db.scalar(
            self._with_details(select(Product)).where(
                Product.slug == slug, Product.status == "active"
            )
        )

    def list(
        self,
        *,
        search: str | None,
        category: str | None,
        collection: str | None = None,
        size: str | None,
        colour: str | None,
        in_stock: bool | None,
        minimum_price: int | None,
        maximum_price: int | None,
        min_rating: int | None = None,
        featured: bool | None = None,
        new_arrival: bool | None = None,
        best_seller: bool | None = None,
        sort: ProductSort,
        page: int,
        page_size: int,
    ) -> tuple[list[Product], int, int]:
        query = select(Product).where(Product.status == "active")
        if search:
            term = f"%{search.strip()}%"
            query = query.where(
                or_(
                    Product.name.ilike(term),
                    Product.brand.ilike(term),
                    Product.description.ilike(term),
                )
            )
        if category:
            query = query.join(Product.category).where(Category.slug == category)
        if collection:
            query = query.join(Product.collection).where(Collection.slug == collection)
        if featured is not None:
            query = query.where(Product.is_featured.is_(featured))
        if new_arrival is not None:
            query = query.where(Product.is_new_arrival.is_(new_arrival))
        if best_seller is not None:
            query = query.where(Product.is_best_seller.is_(best_seller))
        if minimum_price is not None:
            query = query.where(Product.selling_price >= minimum_price)
        if maximum_price is not None:
            query = query.where(Product.selling_price <= maximum_price)
        if min_rating is not None:
            rated_sub = (
                select(Review.product_id)
                .where(Review.is_approved.is_(True))
                .group_by(Review.product_id)
                .having(func.avg(Review.rating) >= min_rating)
            )
            query = query.where(Product.id.in_(rated_sub))
        if size or colour or in_stock:
            query = query.join(Product.variants)
            if size:
                query = query.where(ProductVariant.size == size)
            if colour:
                query = query.where(ProductVariant.colour.ilike(colour))
            if in_stock:
                query = query.join(ProductVariant.inventory).where(
                    Inventory.quantity > Inventory.reserved_quantity
                )
            query = query.distinct()

        count_query = select(func.count()).select_from(query.order_by(None).subquery())
        total = self.db.scalar(count_query) or 0
        order = {
            ProductSort.NEWEST: Product.created_at.desc(),
            ProductSort.PRICE_ASC: Product.selling_price.asc(),
            ProductSort.PRICE_DESC: Product.selling_price.desc(),
            ProductSort.NAME_ASC: Product.name.asc(),
        }[sort]
        query = self._with_details(query).order_by(order).offset((page - 1) * page_size).limit(page_size)
        return list(self.db.scalars(query).unique()), total, ceil(total / page_size) if total else 0

    @staticmethod
    def _with_details(query: Select[tuple[Product]]) -> Select[tuple[Product]]:
        return query.options(
            selectinload(Product.category),
            selectinload(Product.collection),
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
        )
