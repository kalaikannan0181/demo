from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.cache import catalog_cache
from app.database.session import get_db
from app.repositories.catalog import ProductRepository, ProductSort
from app.schemas.catalog import CategoryRead, CollectionRead, ProductList, ProductRead
from app.services.catalog import serialize_product

router = APIRouter()
Database = Annotated[Session, Depends(get_db)]


@router.get("/categories", response_model=list[CategoryRead], tags=["categories"])
def list_categories(db: Database) -> list[CategoryRead]:
    cached = catalog_cache.get("categories")
    if cached is not None:
        return [CategoryRead.model_validate(item) for item in cached]
    result = [CategoryRead.model_validate(item) for item in ProductRepository(db).list_categories()]
    catalog_cache.set("categories", [item.model_dump(mode="json") for item in result])
    return result


@router.get("/categories/{slug}", response_model=CategoryRead, tags=["categories"])
def get_category(slug: str, db: Database) -> CategoryRead:
    category = ProductRepository(db).get_category_by_slug(slug)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return CategoryRead.model_validate(category)


@router.get("/collections", response_model=list[CollectionRead], tags=["collections"])
def list_collections(db: Database) -> list[CollectionRead]:
    return [CollectionRead.model_validate(item) for item in ProductRepository(db).list_collections()]


@router.get("/collections/{slug}", response_model=CollectionRead, tags=["collections"])
def get_collection(slug: str, db: Database) -> CollectionRead:
    collection = ProductRepository(db).get_collection_by_slug(slug)
    if not collection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    return CollectionRead.model_validate(collection)


@router.get("/products/featured", response_model=ProductList, tags=["products"])
def list_featured_products(db: Database, page: int = Query(default=1, ge=1), page_size: int = Query(default=12, ge=1, le=100)) -> ProductList:
    items, total, pages = ProductRepository(db).list(
        search=None, category=None, size=None, colour=None, in_stock=None,
        minimum_price=None, maximum_price=None, featured=True,
        sort=ProductSort.NEWEST, page=page, page_size=page_size,
    )
    return ProductList(items=[serialize_product(item) for item in items], page=page, page_size=page_size, total=total, pages=pages)


@router.get("/products/new-arrivals", response_model=ProductList, tags=["products"])
def list_new_arrivals(db: Database, page: int = Query(default=1, ge=1), page_size: int = Query(default=12, ge=1, le=100)) -> ProductList:
    items, total, pages = ProductRepository(db).list(
        search=None, category=None, size=None, colour=None, in_stock=None,
        minimum_price=None, maximum_price=None, new_arrival=True,
        sort=ProductSort.NEWEST, page=page, page_size=page_size,
    )
    return ProductList(items=[serialize_product(item) for item in items], page=page, page_size=page_size, total=total, pages=pages)


@router.get("/products/best-sellers", response_model=ProductList, tags=["products"])
def list_best_sellers(db: Database, page: int = Query(default=1, ge=1), page_size: int = Query(default=12, ge=1, le=100)) -> ProductList:
    items, total, pages = ProductRepository(db).list(
        search=None, category=None, size=None, colour=None, in_stock=None,
        minimum_price=None, maximum_price=None, best_seller=True,
        sort=ProductSort.NEWEST, page=page, page_size=page_size,
    )
    return ProductList(items=[serialize_product(item) for item in items], page=page, page_size=page_size, total=total, pages=pages)


@router.get("/products", response_model=ProductList, tags=["products"])
def list_products(
    db: Database,
    search: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=140),
    collection: str | None = Query(default=None, max_length=140),
    size: str | None = Query(default=None, max_length=30),
    colour: str | None = Query(default=None, max_length=60),
    in_stock: bool | None = None,
    minimum_price: int | None = Query(default=None, ge=0),
    maximum_price: int | None = Query(default=None, ge=0),
    min_rating: int | None = Query(default=None, ge=1, le=5),
    sort: ProductSort = ProductSort.NEWEST,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=100),
) -> ProductList:
    if minimum_price is not None and maximum_price is not None and minimum_price > maximum_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="minimum_price cannot exceed maximum_price",
        )
    items, total, pages = ProductRepository(db).list(
        search=search,
        category=category,
        collection=collection,
        size=size,
        colour=colour,
        in_stock=in_stock,
        minimum_price=minimum_price,
        maximum_price=maximum_price,
        min_rating=min_rating,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return ProductList(
        items=[serialize_product(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        pages=pages,
    )


@router.get("/products/{slug}", response_model=ProductRead, tags=["products"])
def get_product(slug: str, db: Database) -> ProductRead:
    product = ProductRepository(db).get_by_slug(slug)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return serialize_product(product)
