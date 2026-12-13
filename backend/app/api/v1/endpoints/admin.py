import csv
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import io
import json
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import STAFF_ROLES, AuthContext, require_any_role
from app.core.cache import catalog_cache
from app.core.config import settings
from app.database.session import get_db
from app.integrations.cloudinary import (
    delete_local_media_if_applicable,
    sign_cloudinary_upload,
    upload_media_asset,
)
from app.integrations.razorpay import create_razorpay_refund
from app.integrations.resend import refund_update_html, send_transactional_email, shipment_update_html
from app.models.catalog import Category, Collection, Product, ProductImage, ProductVariant
from app.models.commerce import (
    AdminAuditLog,
    Coupon,
    Inventory,
    InventoryMovement,
    Order,
    OrderStatusHistory,
    PriceHistory,
    Refund,
    Shipment,
)
from app.models.identity import Role, User
from app.schemas.admin import (
    BulkPriceAdjustRequest,
    PriceHistoryRead,
    ProductPriceUpdateRequest,
)
from app.schemas.auth import UserRead
from app.schemas.catalog import (
    CategoryRead,
    CollectionRead,
    ProductImageRead,
    ProductRead,
    VariantRead,
)
from app.schemas.commerce import (
    AdminAuditLogRead,
    AdminCategoryInput,
    AdminCollectionInput,
    AdminCouponInput,
    AdminCouponRead,
    AdminDashboardRead,
    AdminInventoryUpdate,
    AdminMediaCreate,
    AdminMediaUpdate,
    AdminOrderUpdate,
    AdminProductCreate,
    AdminProductUpdate,
    AdminRefundUpdate,
    AdminVariantInput,
    AdminVariantUpdate,
    InventoryMovementRead,
    OrderRead,
    RefundRead,
)
from app.services.auth import user_payload
from app.services.catalog import serialize_product
from app.services.commerce import OrderService
from app.websocket.orders import ws_manager

router = APIRouter(prefix="/admin", tags=["admin"])
Database = Annotated[Session, Depends(get_db)]

AdminUser = Annotated[AuthContext, Depends(require_any_role(*STAFF_ROLES))]
AdminCsrfUser = Annotated[AuthContext, Depends(require_any_role("super_admin", csrf=True))]
ProductCsrf = Annotated[AuthContext, Depends(require_any_role("product_manager", csrf=True))]
InventoryCsrf = Annotated[AuthContext, Depends(require_any_role("inventory_manager", csrf=True))]
OrderCsrf = Annotated[AuthContext, Depends(require_any_role("order_manager", csrf=True))]
FinanceCsrf = Annotated[AuthContext, Depends(require_any_role("finance_manager", csrf=True))]


def _log_admin(
    db: Session,
    admin_user_id: UUID,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        AdminAuditLog(
            admin_user_id=admin_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=json.dumps(details) if details else None,
        )
    )


@router.get("/session", response_model=UserRead)
def admin_session(context: AdminUser) -> UserRead:
    return UserRead(**user_payload(context.user))


@router.get("/dashboard", response_model=AdminDashboardRead)
def admin_dashboard(_: AdminUser, db: Database) -> AdminDashboardRead:
    active_products = db.scalar(select(func.count(Product.id)).where(Product.status == "active")) or 0
    total_customers = (
        db.scalar(
            select(func.count(User.id))
            .join(User.roles)
            .where(Role.name == "customer")
        )
        or 0
    )
    low_stock_variants = (
        db.scalar(
            select(func.count(Inventory.id)).where(
                (Inventory.quantity - Inventory.reserved_quantity) <= Inventory.low_stock_threshold
            )
        )
        or 0
    )
    total_orders = db.scalar(select(func.count(Order.id))) or 0
    pending_orders = (
        db.scalar(select(func.count(Order.id)).where(Order.status.in_(["pending", "confirmed", "processing", "packed"])))
        or 0
    )
    delivered_orders = db.scalar(select(func.count(Order.id)).where(Order.status == "delivered")) or 0
    paid_revenue = db.scalar(
        select(func.coalesce(func.sum(Order.grand_total), 0)).where(
            Order.payment_status.in_(["paid", "cod_collected"]),
            Order.status != "cancelled",
        )
    ) or Decimal("0.00")
    total_refunds = db.scalar(
        select(func.coalesce(func.sum(Refund.amount), 0)).where(Refund.status == "processed")
    ) or Decimal("0.00")
    return AdminDashboardRead(
        active_products=active_products,
        total_customers=total_customers,
        low_stock_variants=low_stock_variants,
        total_orders=total_orders,
        pending_orders=pending_orders,
        delivered_orders=delivered_orders,
        paid_revenue=Decimal(str(paid_revenue)),
        total_refunds=Decimal(str(total_refunds)),
    )


@router.get("/products", response_model=list[ProductRead])
def admin_list_products(_: AdminUser, db: Database) -> list[ProductRead]:
    items = db.scalars(
        select(Product)
        .options(
            selectinload(Product.category),
            selectinload(Product.collection),
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
        )
        .order_by(Product.created_at.desc())
    ).unique()
    return [serialize_product(item) for item in items]


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(data: AdminProductCreate, context: ProductCsrf, db: Database) -> ProductRead:
    category = db.scalar(select(Category).where(Category.slug == data.category_slug))
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    collection = (
        db.scalar(select(Collection).where(Collection.slug == data.collection_slug))
        if data.collection_slug
        else None
    )
    if db.scalar(select(Product).where(Product.slug == data.slug)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Product slug already exists")
    if data.selling_price > data.original_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Selling price cannot exceed original price",
        )
    product = Product(
        category_id=category.id,
        collection_id=collection.id if collection else None,
        name=data.name.strip(),
        slug=data.slug.strip().lower(),
        brand="VAEL",
        description=data.description.strip(),
        original_price=data.original_price,
        selling_price=data.selling_price,
        status="active",
        is_featured=data.is_featured,
        is_new_arrival=data.is_new_arrival,
        is_best_seller=data.is_best_seller,
    )
    db.add(product)
    db.flush()
    db.add(
        ProductImage(
            product_id=product.id,
            media_type="image",
            url=data.image_url,
            alt_text=data.image_alt,
            position=0,
        )
    )
    if data.video_url:
        db.add(
            ProductImage(
                product_id=product.id,
                media_type="video",
                url=data.video_url,
                poster_url=data.image_url,
                alt_text=f"{data.name} drape showcase video",
                position=1,
            )
        )
    for item in data.variants:
        variant = ProductVariant(
            product_id=product.id,
            sku=item.sku.strip().upper(),
            size=item.size.strip(),
            colour=item.colour.strip(),
            colour_hex=item.colour_hex,
            price_override=item.price_override,
            is_active=True,
        )
        db.add(variant)
        db.flush()
        db.add(Inventory(variant_id=variant.id, quantity=item.quantity, reserved_quantity=0))
    _log_admin(db, context.user.id, "product.create", "product", str(product.id), {"slug": product.slug})
    db.commit()
    catalog_cache.invalidate_catalog()
    created = db.scalar(
        select(Product)
        .options(
            selectinload(Product.category),
            selectinload(Product.collection),
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
        )
        .where(Product.id == product.id)
    )
    assert created is not None
    return serialize_product(created)


@router.put("/products/{product_id}", response_model=ProductRead)
def update_product(
    product_id: UUID, data: AdminProductUpdate, context: ProductCsrf, db: Database
) -> ProductRead:
    product = db.scalar(select(Product).where(Product.id == product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    prev_orig = Decimal(str(product.original_price))
    prev_sell = Decimal(str(product.selling_price))
    payload = data.model_dump(exclude_none=True)
    if "category_slug" in payload:
        cat_slug = payload.pop("category_slug")
        category = db.scalar(select(Category).where(Category.slug == cat_slug))
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
        product.category_id = category.id
    if "collection_slug" in payload:
        col_slug = payload.pop("collection_slug")
        if col_slug:
            collection = db.scalar(select(Collection).where(Collection.slug == col_slug))
            if not collection:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
            product.collection_id = collection.id
        else:
            product.collection_id = None
    for field, value in payload.items():
        setattr(product, field, value)
    if product.selling_price > product.original_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Selling price cannot exceed original price",
        )
    if Decimal(str(product.original_price)) != prev_orig or Decimal(str(product.selling_price)) != prev_sell:
        db.add(
            PriceHistory(
                product_id=product.id,
                previous_original_price=prev_orig,
                new_original_price=product.original_price,
                previous_selling_price=prev_sell,
                new_selling_price=product.selling_price,
                reason="Product edit update",
                admin_user_id=context.user.id,
            )
        )
    _log_admin(db, context.user.id, "product.update", "product", str(product.id))
    db.commit()
    catalog_cache.invalidate_catalog()
    refreshed = db.scalar(
        select(Product)
        .options(
            selectinload(Product.category),
            selectinload(Product.collection),
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
        )
        .where(Product.id == product.id)
    )
    assert refreshed is not None
    return serialize_product(refreshed)


@router.post("/products/{product_id}/duplicate", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def duplicate_product(product_id: UUID, context: ProductCsrf, db: Database) -> ProductRead:
    src = db.scalar(
        select(Product)
        .options(
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
        )
        .where(Product.id == product_id)
    )
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    suffix = uuid4().hex[:6]
    clone = Product(
        category_id=src.category_id,
        collection_id=src.collection_id,
        name=f"{src.name} (Copy)",
        slug=f"{src.slug}-copy-{suffix}",
        brand=src.brand,
        description=src.description,
        tax_rate_override=src.tax_rate_override,
        original_price=src.original_price,
        selling_price=src.selling_price,
        status="draft",
        is_featured=False,
        is_new_arrival=False,
        is_best_seller=False,
    )
    db.add(clone)
    db.flush()
    for img in src.images:
        db.add(
            ProductImage(
                product_id=clone.id,
                media_type=img.media_type,
                url=img.url,
                poster_url=img.poster_url,
                alt_text=img.alt_text,
                position=img.position,
            )
        )
    for var in src.variants:
        new_var = ProductVariant(
            product_id=clone.id,
            sku=f"{var.sku}-C{suffix.upper()}",
            size=var.size,
            colour=var.colour,
            colour_hex=var.colour_hex,
            price_override=var.price_override,
            is_active=var.is_active,
        )
        db.add(new_var)
        db.flush()
        qty = var.inventory.quantity if var.inventory else 0
        db.add(Inventory(variant_id=new_var.id, quantity=qty, reserved_quantity=0))
    _log_admin(db, context.user.id, "product.duplicate", "product", str(clone.id), {"source_id": str(src.id)})
    db.commit()
    catalog_cache.invalidate_catalog()
    refreshed = db.scalar(
        select(Product)
        .options(
            selectinload(Product.category),
            selectinload(Product.collection),
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
        )
        .where(Product.id == clone.id)
    )
    assert refreshed is not None
    return serialize_product(refreshed)


@router.get("/price-history", response_model=list[PriceHistoryRead])
def list_price_history(
    _: AdminUser,
    db: Database,
    product_id: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=300),
) -> list[PriceHistoryRead]:
    stmt = select(PriceHistory).order_by(PriceHistory.created_at.desc()).limit(limit)
    if product_id:
        stmt = stmt.where(PriceHistory.product_id == product_id)
    rows = list(db.scalars(stmt))
    product_map = {p.id: p.name for p in db.scalars(select(Product)).all()}
    user_map = {u.id: u.email for u in db.scalars(select(User)).all()}
    return [
        PriceHistoryRead(
            id=r.id,
            product_id=r.product_id,
            product_name=product_map.get(r.product_id),
            previous_original_price=r.previous_original_price,
            new_original_price=r.new_original_price,
            previous_selling_price=r.previous_selling_price,
            new_selling_price=r.new_selling_price,
            reason=r.reason,
            admin_user_id=r.admin_user_id,
            admin_email=user_map.get(r.admin_user_id) if r.admin_user_id else None,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.patch("/products/{product_id}/price", response_model=ProductRead)
def update_product_price(
    product_id: UUID, data: ProductPriceUpdateRequest, context: ProductCsrf, db: Database
) -> ProductRead:
    product = db.scalar(select(Product).where(Product.id == product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if data.selling_price > data.original_price:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Selling price cannot exceed original price",
        )
    db.add(
        PriceHistory(
            product_id=product.id,
            previous_original_price=product.original_price,
            new_original_price=data.original_price,
            previous_selling_price=product.selling_price,
            new_selling_price=data.selling_price,
            reason=data.reason,
            admin_user_id=context.user.id,
        )
    )
    product.original_price = data.original_price
    product.selling_price = data.selling_price
    _log_admin(
        db,
        context.user.id,
        "price.update",
        "product",
        str(product.id),
        {"selling_price": str(data.selling_price), "original_price": str(data.original_price), "reason": data.reason},
    )
    db.commit()
    catalog_cache.invalidate_catalog()
    refreshed = db.scalar(
        select(Product)
        .options(
            selectinload(Product.category),
            selectinload(Product.collection),
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.inventory),
        )
        .where(Product.id == product.id)
    )
    assert refreshed is not None
    return serialize_product(refreshed)


@router.post("/pricing/bulk", response_model=list[ProductRead])
def bulk_adjust_prices(data: BulkPriceAdjustRequest, context: ProductCsrf, db: Database) -> list[ProductRead]:
    products = list(db.scalars(select(Product).where(Product.id.in_(data.product_ids))))
    if not products:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No matching products found")
    for product in products:
        prev_orig = Decimal(str(product.original_price))
        prev_sell = Decimal(str(product.selling_price))
        if data.adjustment_type == "percent_discount":
            new_sell = (prev_orig * (Decimal("100") - data.value) / Decimal("100")).quantize(Decimal("0.01"))
            new_orig = prev_orig
        elif data.adjustment_type == "fixed_discount":
            new_sell = max(Decimal("1.00"), (prev_sell - data.value).quantize(Decimal("0.01")))
            new_orig = prev_orig
        else:
            factor = (Decimal("100") + data.value) / Decimal("100")
            new_orig = (prev_orig * factor).quantize(Decimal("0.01"))
            new_sell = (prev_sell * factor).quantize(Decimal("0.01"))
        new_sell = max(Decimal("1.00"), min(new_sell, new_orig))
        db.add(
            PriceHistory(
                product_id=product.id,
                previous_original_price=prev_orig,
                new_original_price=new_orig,
                previous_selling_price=prev_sell,
                new_selling_price=new_sell,
                reason=data.reason,
                admin_user_id=context.user.id,
            )
        )
        product.original_price = new_orig
        product.selling_price = new_sell
    _log_admin(
        db,
        context.user.id,
        "price.bulk_adjust",
        "product",
        None,
        {"count": len(products), "type": data.adjustment_type, "value": str(data.value)},
    )
    db.commit()
    catalog_cache.invalidate_catalog()
    refreshed = list(
        db.scalars(
            select(Product)
            .options(
                selectinload(Product.category),
                selectinload(Product.collection),
                selectinload(Product.images),
                selectinload(Product.variants).selectinload(ProductVariant.inventory),
            )
            .where(Product.id.in_(data.product_ids))
        ).unique()
    )
    return [serialize_product(p) for p in refreshed]


@router.post("/products/{product_id}/variants", response_model=VariantRead, status_code=status.HTTP_201_CREATED)
def add_product_variant(
    product_id: UUID, data: AdminVariantInput, context: ProductCsrf, db: Database
) -> VariantRead:
    product = db.scalar(select(Product).where(Product.id == product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if db.scalar(select(ProductVariant).where(ProductVariant.sku == data.sku.strip().upper())):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="SKU already exists")
    variant = ProductVariant(
        product_id=product.id,
        sku=data.sku.strip().upper(),
        size=data.size.strip(),
        colour=data.colour.strip(),
        colour_hex=data.colour_hex,
        price_override=data.price_override,
        is_active=True,
    )
    db.add(variant)
    db.flush()
    db.add(Inventory(variant_id=variant.id, quantity=data.quantity, reserved_quantity=0))
    _log_admin(db, context.user.id, "variant.create", "product_variant", variant.sku)
    db.commit()
    catalog_cache.invalidate_catalog()
    return VariantRead(
        id=variant.id,
        sku=variant.sku,
        size=variant.size,
        colour=variant.colour,
        colour_hex=variant.colour_hex,
        price_override=variant.price_override,
        available_quantity=data.quantity,
    )


@router.patch("/variants/{variant_id}", response_model=VariantRead)
def update_product_variant(
    variant_id: UUID, data: AdminVariantUpdate, context: ProductCsrf, db: Database
) -> VariantRead:
    variant = db.scalar(
        select(ProductVariant)
        .options(selectinload(ProductVariant.inventory))
        .where(ProductVariant.id == variant_id)
    )
    if not variant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found")
    if data.sku is not None:
        variant.sku = data.sku.strip().upper()
    if data.size is not None:
        variant.size = data.size.strip()
    if data.colour is not None:
        variant.colour = data.colour.strip()
    if data.colour_hex is not None:
        variant.colour_hex = data.colour_hex
    if data.clear_price_override:
        variant.price_override = None
    elif data.price_override is not None:
        variant.price_override = data.price_override
    if data.is_active is not None:
        variant.is_active = data.is_active
    if data.quantity is not None and variant.inventory:
        if data.quantity < variant.inventory.reserved_quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Quantity cannot be less than reserved quantity",
            )
        delta = data.quantity - variant.inventory.quantity
        variant.inventory.quantity = data.quantity
        variant.inventory.version += 1
        db.add(
            InventoryMovement(
                variant_id=variant.id,
                change_amount=delta,
                reason="admin_variant_update",
                actor_user_id=context.user.id,
            )
        )
    _log_admin(db, context.user.id, "variant.update", "product_variant", str(variant.id))
    db.commit()
    db.refresh(variant)
    catalog_cache.invalidate_catalog()
    available = (
        max(0, variant.inventory.quantity - variant.inventory.reserved_quantity)
        if variant.inventory
        else 0
    )
    return VariantRead(
        id=variant.id,
        sku=variant.sku,
        size=variant.size,
        colour=variant.colour,
        colour_hex=variant.colour_hex,
        price_override=variant.price_override,
        available_quantity=available,
    )


@router.delete("/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product_variant(variant_id: UUID, context: ProductCsrf, db: Database) -> None:
    variant = db.scalar(select(ProductVariant).where(ProductVariant.id == variant_id))
    if not variant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found")
    variant.is_active = False
    _log_admin(db, context.user.id, "variant.deactivate", "product_variant", str(variant.id))
    db.commit()
    catalog_cache.invalidate_catalog()


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_product(product_id: UUID, context: ProductCsrf, db: Database) -> None:
    product = db.scalar(select(Product).where(Product.id == product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    product.status = "archived"
    _log_admin(db, context.user.id, "product.archive", "product", str(product.id))
    db.commit()
    catalog_cache.invalidate_catalog()


# --- Admin-Only Product Image & Video Media Management ---

@router.post("/media/cloudinary-signature")
def media_upload_signature(context: ProductCsrf, folder: str = "vael-sarees") -> dict:
    _ = context
    return sign_cloudinary_upload(folder=folder)


@router.get("/product-images")
def list_all_product_images(_: AdminUser, db: Database) -> list[dict]:
    rows = db.scalars(
        select(ProductImage)
        .options(selectinload(ProductImage.product))
        .order_by(ProductImage.product_id, ProductImage.position)
    )
    return [
        {
            "id": str(img.id),
            "product_id": str(img.product_id),
            "product_name": img.product.name if img.product else "Product",
            "product_slug": img.product.slug if img.product else "",
            "media_type": img.media_type,
            "url": img.url,
            "poster_url": img.poster_url,
            "alt_text": img.alt_text,
            "position": img.position,
        }
        for img in rows
    ]


@router.post("/product-images/{media_id}/set-primary", response_model=ProductImageRead)
def set_primary_product_image(media_id: UUID, context: ProductCsrf, db: Database) -> ProductImageRead:
    media = db.scalar(select(ProductImage).where(ProductImage.id == media_id))
    if not media:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")
    siblings = list(
        db.scalars(
            select(ProductImage)
            .where(ProductImage.product_id == media.product_id)
            .order_by(ProductImage.position)
        )
    )
    pos = 1
    for item in siblings:
        if item.id == media.id:
            item.position = 0
        else:
            item.position = pos
            pos += 1
    _log_admin(db, context.user.id, "media.set_primary", "product_media", str(media.id))
    db.commit()
    db.refresh(media)
    catalog_cache.invalidate_catalog()
    return ProductImageRead.model_validate(media)


@router.put("/products/{product_id}/images/reorder", response_model=list[ProductImageRead])
def reorder_product_images(
    product_id: UUID, media_ids: list[UUID], context: ProductCsrf, db: Database
) -> list[ProductImageRead]:
    items = list(db.scalars(select(ProductImage).where(ProductImage.product_id == product_id)))
    if not items:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No media found for product")
    order_map = {mid: idx for idx, mid in enumerate(media_ids)}
    for item in items:
        if item.id in order_map:
            item.position = order_map[item.id]
    _log_admin(db, context.user.id, "media.reorder", "product", str(product_id))
    db.commit()
    catalog_cache.invalidate_catalog()
    refreshed = list(
        db.scalars(select(ProductImage).where(ProductImage.product_id == product_id).order_by(ProductImage.position))
    )
    return [ProductImageRead.model_validate(m) for m in refreshed]


@router.post("/products/{product_id}/media/upload", response_model=ProductImageRead, status_code=status.HTTP_201_CREATED)
async def upload_product_media(
    product_id: UUID,
    context: ProductCsrf,
    db: Database,
    file: UploadFile = File(...),
    alt_text: str = Form(default="Saree atelier showcase"),
    poster_url: str | None = Form(default=None),
    position: int = Form(default=0),
) -> ProductImageRead:
    product = db.scalar(select(Product).where(Product.id == product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    content = await file.read()
    try:
        url, public_id, media_type = upload_media_asset(
            filename=file.filename or "asset",
            content=content,
            content_type=file.content_type or "application/octet-stream",
        )
    except ValueError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err)) from None

    media = ProductImage(
        product_id=product.id,
        media_type=media_type,
        url=url,
        poster_url=poster_url,
        public_id=public_id,
        alt_text=alt_text.strip() or product.name,
        position=position,
    )
    db.add(media)
    _log_admin(
        db,
        context.user.id,
        "media.upload",
        "product_media",
        str(product.id),
        {"media_type": media_type, "url": url},
    )
    db.commit()
    db.refresh(media)
    catalog_cache.invalidate_catalog()
    return ProductImageRead.model_validate(media)


@router.post("/products/{product_id}/media", response_model=ProductImageRead, status_code=status.HTTP_201_CREATED)
def add_product_media(
    product_id: UUID, data: AdminMediaCreate, context: ProductCsrf, db: Database
) -> ProductImageRead:
    product = db.scalar(select(Product).where(Product.id == product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    media = ProductImage(
        product_id=product.id,
        media_type=data.media_type,
        url=data.url.strip(),
        poster_url=data.poster_url.strip() if data.poster_url else None,
        alt_text=data.alt_text.strip(),
        position=data.position,
    )
    db.add(media)
    _log_admin(
        db,
        context.user.id,
        "media.create",
        "product_media",
        str(product.id),
        {"media_type": data.media_type, "url": media.url},
    )
    db.commit()
    db.refresh(media)
    catalog_cache.invalidate_catalog()
    return ProductImageRead.model_validate(media)


@router.patch("/media/{media_id}", response_model=ProductImageRead)
def update_product_media(
    media_id: UUID, data: AdminMediaUpdate, context: ProductCsrf, db: Database
) -> ProductImageRead:
    media = db.scalar(select(ProductImage).where(ProductImage.id == media_id))
    if not media:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(media, field, value.strip() if isinstance(value, str) else value)
    _log_admin(db, context.user.id, "media.update", "product_media", str(media.id))
    db.commit()
    db.refresh(media)
    catalog_cache.invalidate_catalog()
    return ProductImageRead.model_validate(media)


@router.delete("/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product_media(media_id: UUID, context: ProductCsrf, db: Database) -> None:
    media = db.scalar(select(ProductImage).where(ProductImage.id == media_id))
    if not media:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")
    delete_local_media_if_applicable(media.public_id, media.media_type)
    _log_admin(
        db,
        context.user.id,
        "media.delete",
        "product_media",
        str(media.id),
        {"media_type": media.media_type, "url": media.url},
    )
    db.delete(media)
    db.commit()
    catalog_cache.invalidate_catalog()


# --- Categories & Collections ---

@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(data: AdminCategoryInput, context: ProductCsrf, db: Database) -> CategoryRead:
    cat = Category(**data.model_dump())
    db.add(cat)
    _log_admin(db, context.user.id, "category.create", "category", data.slug)
    db.commit()
    db.refresh(cat)
    catalog_cache.invalidate_catalog()
    return CategoryRead.model_validate(cat)


@router.put("/categories/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: UUID, data: AdminCategoryInput, context: ProductCsrf, db: Database
) -> CategoryRead:
    cat = db.scalar(select(Category).where(Category.id == category_id))
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    for field, value in data.model_dump().items():
        setattr(cat, field, value)
    _log_admin(db, context.user.id, "category.update", "category", str(cat.id))
    db.commit()
    db.refresh(cat)
    catalog_cache.invalidate_catalog()
    return CategoryRead.model_validate(cat)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: UUID, context: ProductCsrf, db: Database) -> None:
    cat = db.scalar(select(Category).where(Category.id == category_id))
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    cat.is_active = False
    _log_admin(db, context.user.id, "category.deactivate", "category", str(cat.id))
    db.commit()
    catalog_cache.invalidate_catalog()


@router.post("/collections", response_model=CollectionRead, status_code=status.HTTP_201_CREATED)
def create_collection(data: AdminCollectionInput, context: ProductCsrf, db: Database) -> CollectionRead:
    col = Collection(**data.model_dump())
    db.add(col)
    _log_admin(db, context.user.id, "collection.create", "collection", data.slug)
    db.commit()
    db.refresh(col)
    catalog_cache.invalidate_catalog()
    return CollectionRead.model_validate(col)


@router.put("/collections/{collection_id}", response_model=CollectionRead)
def update_collection(
    collection_id: UUID, data: AdminCollectionInput, context: ProductCsrf, db: Database
) -> CollectionRead:
    col = db.scalar(select(Collection).where(Collection.id == collection_id))
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    for field, value in data.model_dump().items():
        setattr(col, field, value)
    _log_admin(db, context.user.id, "collection.update", "collection", str(col.id))
    db.commit()
    db.refresh(col)
    catalog_cache.invalidate_catalog()
    return CollectionRead.model_validate(col)


@router.delete("/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(collection_id: UUID, context: ProductCsrf, db: Database) -> None:
    col = db.scalar(select(Collection).where(Collection.id == collection_id))
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    col.is_active = False
    _log_admin(db, context.user.id, "collection.deactivate", "collection", str(col.id))
    db.commit()
    catalog_cache.invalidate_catalog()


@router.get("/inventory/export")
def export_inventory_csv(_: AdminUser, db: Database) -> StreamingResponse:
    rows = list_inventory(_, db)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["SKU", "Product", "Size", "Colour", "On Hand", "Reserved", "Available", "Low Stock Threshold"])
    for item in rows:
        writer.writerow(
            [
                item["sku"],
                item["product_name"],
                item["size"],
                item["colour"],
                item["quantity"],
                item["reserved_quantity"],
                item["available_quantity"],
                item["low_stock_threshold"],
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vael-inventory.csv"},
    )


# --- Inventory ---

@router.get("/inventory")
def list_inventory(_: AdminUser, db: Database) -> list[dict]:
    rows = db.scalars(
        select(Inventory).options(selectinload(Inventory.variant).selectinload(ProductVariant.product))
    )
    return [
        {
            "variant_id": str(inv.variant_id),
            "sku": inv.variant.sku,
            "product_name": inv.variant.product.name,
            "size": inv.variant.size,
            "colour": inv.variant.colour,
            "quantity": inv.quantity,
            "reserved_quantity": inv.reserved_quantity,
            "available_quantity": max(0, inv.quantity - inv.reserved_quantity),
            "low_stock_threshold": inv.low_stock_threshold,
        }
        for inv in rows
    ]


@router.get("/inventory/low-stock")
def list_low_stock(_: AdminUser, db: Database) -> list[dict]:
    return [
        item
        for item in list_inventory(_, db)
        if item["available_quantity"] <= item["low_stock_threshold"]
    ]


@router.get("/inventory/movements", response_model=list[InventoryMovementRead])
def list_inventory_movements(_: AdminUser, db: Database, limit: int = Query(default=50, ge=1, le=200)) -> list[InventoryMovementRead]:
    rows = db.scalars(select(InventoryMovement).order_by(InventoryMovement.created_at.desc()).limit(limit))
    return [InventoryMovementRead.model_validate(r) for r in rows]


@router.get("/inventory/{variant_id}")
def get_variant_inventory(variant_id: UUID, _: AdminUser, db: Database) -> dict:
    inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory record not found")
    return {
        "variant_id": str(variant_id),
        "quantity": inv.quantity,
        "reserved_quantity": inv.reserved_quantity,
        "available_quantity": max(0, inv.quantity - inv.reserved_quantity),
        "low_stock_threshold": inv.low_stock_threshold,
    }


@router.patch("/inventory/{variant_id}")
def update_inventory(
    variant_id: UUID, data: AdminInventoryUpdate, context: InventoryCsrf, db: Database
) -> dict:
    inventory = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
    if not inventory:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory record not found")
    if data.quantity < inventory.reserved_quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quantity cannot be less than reserved quantity",
        )
    delta = data.quantity - inventory.quantity
    inventory.quantity = data.quantity
    if data.low_stock_threshold is not None:
        inventory.low_stock_threshold = data.low_stock_threshold
    inventory.version += 1
    db.add(
        InventoryMovement(
            variant_id=variant_id,
            change_amount=delta,
            reason=data.reason,
            actor_user_id=context.user.id,
        )
    )
    _log_admin(db, context.user.id, "inventory.update", "inventory", str(variant_id), {"delta": delta})
    db.commit()
    catalog_cache.invalidate_catalog()
    return {
        "variant_id": str(variant_id),
        "quantity": inventory.quantity,
        "reserved_quantity": inventory.reserved_quantity,
        "available_quantity": inventory.quantity - inventory.reserved_quantity,
    }


# --- Coupons ---

@router.get("/coupons", response_model=list[AdminCouponRead])
def list_coupons(_: AdminUser, db: Database) -> list[AdminCouponRead]:
    rows = db.scalars(select(Coupon).order_by(Coupon.created_at.desc()))
    return [AdminCouponRead.model_validate(c) for c in rows]


@router.post("/coupons", response_model=AdminCouponRead, status_code=status.HTTP_201_CREATED)
def create_coupon(data: AdminCouponInput, context: FinanceCsrf, db: Database) -> AdminCouponRead:
    now = datetime.now(UTC)
    coupon = Coupon(
        code=data.code.strip().upper(),
        discount_type=data.discount_type,
        discount_value=data.discount_value,
        minimum_order_value=data.minimum_order_value,
        maximum_discount=data.maximum_discount,
        usage_limit=data.usage_limit,
        per_user_limit=data.per_user_limit,
        starts_at=now - timedelta(minutes=1),
        expires_at=now + timedelta(days=data.expires_days),
        is_active=data.is_active,
    )
    db.add(coupon)
    _log_admin(db, context.user.id, "coupon.create", "coupon", coupon.code)
    db.commit()
    db.refresh(coupon)
    return AdminCouponRead.model_validate(coupon)


@router.put("/coupons/{coupon_id}", response_model=AdminCouponRead)
def update_coupon(
    coupon_id: UUID, data: AdminCouponInput, context: FinanceCsrf, db: Database
) -> AdminCouponRead:
    coupon = db.scalar(select(Coupon).where(Coupon.id == coupon_id))
    if not coupon:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found")
    coupon.code = data.code.strip().upper()
    coupon.discount_type = data.discount_type
    coupon.discount_value = data.discount_value
    coupon.minimum_order_value = data.minimum_order_value
    coupon.maximum_discount = data.maximum_discount
    coupon.usage_limit = data.usage_limit
    coupon.per_user_limit = data.per_user_limit
    coupon.is_active = data.is_active
    _log_admin(db, context.user.id, "coupon.update", "coupon", coupon.code)
    db.commit()
    db.refresh(coupon)
    return AdminCouponRead.model_validate(coupon)


@router.delete("/coupons/{coupon_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_coupon(coupon_id: UUID, context: FinanceCsrf, db: Database) -> None:
    coupon = db.scalar(select(Coupon).where(Coupon.id == coupon_id))
    if not coupon:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found")
    coupon.is_active = False
    _log_admin(db, context.user.id, "coupon.deactivate", "coupon", coupon.code)
    db.commit()


# --- Orders & Refunds ---

@router.get("/orders", response_model=list[OrderRead])
def admin_list_orders(_: AdminUser, db: Database) -> list[OrderRead]:
    svc = OrderService(db)
    orders = db.scalars(OrderService._order_query().order_by(Order.created_at.desc())).unique()
    return [svc.serialize_order(o, include_admin_details=True) for o in orders]


@router.get("/orders/{order_number}", response_model=OrderRead)
def admin_get_order(order_number: str, _: AdminUser, db: Database) -> OrderRead:
    svc = OrderService(db)
    order = db.scalar(OrderService._order_query().where(Order.order_number == order_number))
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return svc.serialize_order(order, include_admin_details=True)


VALID_ORDER_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"pending", "confirmed", "processing", "packed", "shipped", "cancelled"},
    "confirmed": {"confirmed", "processing", "packed", "shipped", "out_for_delivery", "delivered", "cancelled"},
    "processing": {"processing", "packed", "shipped", "out_for_delivery", "delivered", "cancelled"},
    "packed": {"packed", "shipped", "out_for_delivery", "delivered", "cancelled"},
    "shipped": {"shipped", "out_for_delivery", "delivered", "return_requested"},
    "out_for_delivery": {"out_for_delivery", "delivered", "return_requested"},
    "delivered": {"delivered", "return_requested", "returned", "refund_processing", "refunded"},
    "cancelled": {"cancelled", "refund_processing", "refunded"},
    "return_requested": {"return_requested", "returned", "refund_processing", "refunded"},
    "returned": {"returned", "refund_processing", "refunded"},
    "refund_processing": {"refund_processing", "refunded"},
    "refunded": {"refunded"},
}


@router.patch("/orders/{order_number}", response_model=OrderRead)
@router.patch("/orders/{order_number}/status", response_model=OrderRead)
async def admin_update_order(
    order_number: str,
    data: AdminOrderUpdate,
    context: OrderCsrf,
    db: Database,
    background_tasks: BackgroundTasks,
) -> OrderRead:
    order = db.scalar(OrderService._order_query().where(Order.order_number == order_number))
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    prev = order.status
    if data.status:
        allowed_next = VALID_ORDER_TRANSITIONS.get(prev, set())
        if data.status not in allowed_next:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Invalid order transition from '{prev}' to '{data.status}'",
            )
        order.status = data.status
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev,
                to_status=data.status,
                note=data.note or "Updated by administrator",
                actor_user_id=context.user.id,
            )
        )
    if data.payment_status:
        order.payment_status = data.payment_status
    if data.courier_name or data.tracking_number or data.shipment_status:
        if not order.shipment:
            order.shipment = Shipment(order_id=order.id, status="pending")
            db.add(order.shipment)
        if data.courier_name:
            order.shipment.courier_name = data.courier_name
        if data.tracking_number:
            order.shipment.tracking_number = data.tracking_number
        if data.shipment_status:
            order.shipment.status = data.shipment_status
        elif data.status == "shipped":
            order.shipment.status = "in_transit"
        elif data.status == "delivered":
            order.shipment.status = "delivered"
            order.shipment.estimated_delivery_at = datetime.now(UTC)
    _log_admin(db, context.user.id, "order.update", "order", order.order_number, data.model_dump(exclude_none=True))
    db.commit()
    refreshed = db.scalar(OrderService._order_query().where(Order.id == order.id))
    assert refreshed is not None
    await ws_manager.notify_order_update(
        refreshed.user_id,
        {
            "type": "order.status_updated",
            "order_number": refreshed.order_number,
            "status": refreshed.status,
            "shipment_status": refreshed.shipment.status if refreshed.shipment else None,
            "tracking_number": refreshed.shipment.tracking_number if refreshed.shipment else None,
        },
    )
    if data.status in {"shipped", "out_for_delivery", "delivered"} and refreshed.shipment:
        customer = db.scalar(select(User).where(User.id == refreshed.user_id))
        if customer:
            background_tasks.add_task(
                send_transactional_email,
                to=customer.email,
                subject=f"Shipment Update ({refreshed.status.replace('_', ' ').title()}) — {refreshed.order_number}",
                html=shipment_update_html(
                    full_name=customer.full_name,
                    order_number=refreshed.order_number,
                    status=refreshed.status,
                    courier=refreshed.shipment.courier_name,
                    tracking_number=refreshed.shipment.tracking_number,
                ),
            )
    return OrderService(db).serialize_order(refreshed, include_admin_details=True)


@router.get("/refunds", response_model=list[RefundRead])
def admin_list_refunds(_: AdminUser, db: Database) -> list[RefundRead]:
    rows = db.scalars(select(Refund).order_by(Refund.created_at.desc()))
    return [RefundRead.model_validate(r) for r in rows]


@router.patch("/refunds/{refund_id}", response_model=RefundRead)
def admin_review_refund(
    refund_id: UUID,
    data: AdminRefundUpdate,
    context: FinanceCsrf,
    db: Database,
    background_tasks: BackgroundTasks,
) -> RefundRead:
    refund = db.scalar(select(Refund).options(selectinload(Refund.payment)).where(Refund.id == refund_id))
    if not refund:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Refund request not found")
    refund.status = data.status
    if data.reason:
        refund.reason = data.reason
    _log_admin(db, context.user.id, f"refund.{data.status}", "refund", str(refund.id))
    db.commit()
    db.refresh(refund)
    order = db.scalar(select(Order).where(Order.id == refund.payment.order_id)) if refund.payment else None
    customer = db.scalar(select(User).where(User.id == order.user_id)) if order else None
    if customer and order:
        background_tasks.add_task(
            send_transactional_email,
            to=customer.email,
            subject=f"Refund {data.status.title()} — {order.order_number}",
            html=refund_update_html(
                full_name=customer.full_name,
                order_number=order.order_number,
                amount=str(refund.amount),
                status=data.status,
            ),
        )
    return RefundRead.model_validate(refund)


@router.post("/refunds/{refund_id}/process", response_model=RefundRead)
def admin_process_refund(
    refund_id: UUID,
    context: FinanceCsrf,
    db: Database,
    background_tasks: BackgroundTasks,
) -> RefundRead:
    refund = db.scalar(
        select(Refund).options(selectinload(Refund.payment)).where(Refund.id == refund_id)
    )
    if not refund:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Refund request not found")
    if refund.status not in {"requested", "approved"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot process refund in status '{refund.status}'",
        )
    payment = refund.payment
    order = db.scalar(select(Order).where(Order.id == payment.order_id))
    if payment.provider == "cod":
        refund.status = "processed"
        if order:
            order.payment_status = "refunded"
            order.status = "refunded"
    else:
        if settings.APP_ENV == "production" and not payment.provider_payment_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot refund online order without a captured payment transaction ID",
            )
        try:
            rzp_refund = create_razorpay_refund(
                payment.provider_payment_id or "pay_test",
                int(refund.amount * 100),
                refund.reason,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
        refund.provider_refund_id = rzp_refund.get("id")
        rzp_status = rzp_refund.get("status", "processed")
        if rzp_status == "processed":
            refund.status = "processed"
            if order:
                order.payment_status = "refunded"
                order.status = "refunded"
        else:
            refund.status = "processing"
            if order:
                order.status = "refund_processing"
    _log_admin(db, context.user.id, "refund.process", "refund", str(refund.id))
    db.commit()
    db.refresh(refund)
    customer = db.scalar(select(User).where(User.id == order.user_id)) if order else None
    if customer and order:
        background_tasks.add_task(
            send_transactional_email,
            to=customer.email,
            subject=f"Refund {refund.status.title()} — {order.order_number}",
            html=refund_update_html(
                full_name=customer.full_name,
                order_number=order.order_number,
                amount=str(refund.amount),
                status=refund.status,
            ),
        )
    return RefundRead.model_validate(refund)


@router.get("/customers", response_model=list[UserRead])
def admin_list_customers(_: AdminUser, db: Database) -> list[UserRead]:
    users = db.scalars(
        select(User).options(selectinload(User.roles)).order_by(User.created_at.desc())
    ).unique()
    return [UserRead(**user_payload(u)) for u in users]


@router.get("/audit-logs", response_model=list[AdminAuditLogRead])
def admin_audit_logs(_: AdminUser, db: Database, limit: int = Query(default=50, ge=1, le=200)) -> list[AdminAuditLogRead]:
    logs = db.scalars(select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(limit))
    return [AdminAuditLogRead.model_validate(item) for item in logs]
