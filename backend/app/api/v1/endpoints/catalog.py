import hashlib
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.cache import catalog_cache
from app.core.config import settings
from app.database.session import get_db
from app.repositories.catalog import ProductRepository, ProductSort
from app.schemas.catalog import CategoryRead, CollectionRead, ProductList, ProductRead
from app.services.catalog import serialize_product

router = APIRouter()
Database = Annotated[Session, Depends(get_db)]


@router.get("/categories", response_model=list[CategoryRead], tags=["categories"])
def list_categories(db: Database) -> list[CategoryRead]:
    cached = catalog_cache.get("vael:categories")
    if cached is not None:
        return [CategoryRead.model_validate(item) for item in cached]
    result = [CategoryRead.model_validate(item) for item in ProductRepository(db).list_categories()]
    catalog_cache.set(
        "vael:categories",
        [item.model_dump(mode="json") for item in result],
        ttl_seconds=settings.CACHE_CATALOG_TTL_SECONDS,
    )
    return result


@router.get("/categories/{slug}", response_model=CategoryRead, tags=["categories"])
def get_category(slug: str, db: Database) -> CategoryRead:
    category = ProductRepository(db).get_category_by_slug(slug)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return CategoryRead.model_validate(category)


@router.get("/collections", response_model=list[CollectionRead], tags=["collections"])
def list_collections(db: Database) -> list[CollectionRead]:
    cached = catalog_cache.get("vael:collections")
    if cached is not None:
        return [CollectionRead.model_validate(item) for item in cached]
    result = [CollectionRead.model_validate(item) for item in ProductRepository(db).list_collections()]
    catalog_cache.set(
        "vael:collections",
        [item.model_dump(mode="json") for item in result],
        ttl_seconds=settings.CACHE_CATALOG_TTL_SECONDS,
    )
    return result


@router.get("/collections/{slug}", response_model=CollectionRead, tags=["collections"])
def get_collection(slug: str, db: Database) -> CollectionRead:
    collection = ProductRepository(db).get_collection_by_slug(slug)
    if not collection:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    return CollectionRead.model_validate(collection)


@router.get("/products/featured", response_model=ProductList, tags=["products"])
def list_featured_products(db: Database, page: int = Query(default=1, ge=1), page_size: int = Query(default=12, ge=1, le=100)) -> ProductList:
    cache_key = f"vael:products:list:featured:{page}:{page_size}"
    cached = catalog_cache.get(cache_key)
    if cached is not None:
        return ProductList.model_validate(cached)
    items, total, pages = ProductRepository(db).list(
        search=None, category=None, size=None, colour=None, in_stock=None,
        minimum_price=None, maximum_price=None, featured=True,
        sort=ProductSort.NEWEST, page=page, page_size=page_size,
    )
    res = ProductList(items=[serialize_product(item) for item in items], page=page, page_size=page_size, total=total, pages=pages)
    catalog_cache.set(cache_key, res.model_dump(mode="json"))
    return res


@router.get("/products/new-arrivals", response_model=ProductList, tags=["products"])
def list_new_arrivals(db: Database, page: int = Query(default=1, ge=1), page_size: int = Query(default=12, ge=1, le=100)) -> ProductList:
    cache_key = f"vael:products:list:new_arrivals:{page}:{page_size}"
    cached = catalog_cache.get(cache_key)
    if cached is not None:
        return ProductList.model_validate(cached)
    items, total, pages = ProductRepository(db).list(
        search=None, category=None, size=None, colour=None, in_stock=None,
        minimum_price=None, maximum_price=None, new_arrival=True,
        sort=ProductSort.NEWEST, page=page, page_size=page_size,
    )
    res = ProductList(items=[serialize_product(item) for item in items], page=page, page_size=page_size, total=total, pages=pages)
    catalog_cache.set(cache_key, res.model_dump(mode="json"))
    return res


@router.get("/products/best-sellers", response_model=ProductList, tags=["products"])
def list_best_sellers(db: Database, page: int = Query(default=1, ge=1), page_size: int = Query(default=12, ge=1, le=100)) -> ProductList:
    cache_key = f"vael:products:list:best_sellers:{page}:{page_size}"
    cached = catalog_cache.get(cache_key)
    if cached is not None:
        return ProductList.model_validate(cached)
    items, total, pages = ProductRepository(db).list(
        search=None, category=None, size=None, colour=None, in_stock=None,
        minimum_price=None, maximum_price=None, best_seller=True,
        sort=ProductSort.NEWEST, page=page, page_size=page_size,
    )
    res = ProductList(items=[serialize_product(item) for item in items], page=page, page_size=page_size, total=total, pages=pages)
    catalog_cache.set(cache_key, res.model_dump(mode="json"))
    return res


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
    params_digest = hashlib.sha256(
        f"{search}|{category}|{collection}|{size}|{colour}|{in_stock}|{minimum_price}|{maximum_price}|{min_rating}|{sort.value}|{page}|{page_size}".encode()
    ).hexdigest()[:16]
    cache_key = f"vael:products:list:{params_digest}"
    cached = catalog_cache.get(cache_key)
    if cached is not None:
        return ProductList.model_validate(cached)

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
    res = ProductList(
        items=[serialize_product(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        pages=pages,
    )
    catalog_cache.set(cache_key, res.model_dump(mode="json"))
    return res


@router.get("/products/{slug}", response_model=ProductRead, tags=["products"])
def get_product(slug: str, db: Database) -> ProductRead:
    cache_key = f"vael:products:{slug}"
    cached = catalog_cache.get(cache_key)
    if cached is not None:
        return ProductRead.model_validate(cached)
    product = ProductRepository(db).get_by_slug(slug)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    res = serialize_product(product)
    catalog_cache.set(cache_key, res.model_dump(mode="json"))
    return res
