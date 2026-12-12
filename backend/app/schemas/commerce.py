from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import AddressCreate
from app.schemas.catalog import ProductRead


class CartItemAdd(BaseModel):
    variant_id: UUID
    quantity: int = Field(default=1, ge=1, le=20)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0, le=20)


class CartMergeRequest(BaseModel):
    items: list[CartItemAdd] = Field(default_factory=list)


class CartItemRead(BaseModel):
    id: UUID
    variant_id: UUID
    product_id: UUID
    product_slug: str
    product_name: str
    category_name: str
    image_url: str
    sku: str
    size: str
    colour: str
    unit_price: Decimal
    original_price: Decimal
    quantity: int
    line_total: Decimal
    available_quantity: int


class CartRead(BaseModel):
    id: UUID
    items: list[CartItemRead]
    item_count: int
    subtotal: Decimal
    tax_total: Decimal
    shipping_total: Decimal
    grand_total: Decimal


class WishlistAddRequest(BaseModel):
    product_id: UUID | None = None
    product_slug: str | None = None


class WishlistMoveToCartRequest(BaseModel):
    variant_id: UUID | None = None


class WishlistItemRead(BaseModel):
    id: UUID
    product: ProductRead
    created_at: datetime


class WishlistRead(BaseModel):
    id: UUID
    items: list[WishlistItemRead]


class CouponValidateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    subtotal: Decimal = Field(ge=0)


class CouponValidateResponse(BaseModel):
    valid: bool
    code: str
    discount_amount: Decimal
    message: str


class CheckoutRequest(BaseModel):
    address_id: UUID | None = None
    shipping_address: AddressCreate | None = None
    coupon_code: str | None = Field(default=None, max_length=40)
    payment_method: Literal["razorpay_test", "upi", "cod"] = "razorpay_test"
    idempotency_key: str | None = Field(default=None, max_length=100)


class CheckoutPreviewRequest(BaseModel):
    coupon_code: str | None = Field(default=None, max_length=40)


class CheckoutPreviewResponse(BaseModel):
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    shipping_total: Decimal
    grand_total: Decimal
    coupon_valid: bool = False
    coupon_code: str | None = None
    coupon_message: str | None = None


class PaymentVerifyRequest(BaseModel):
    provider_order_id: str | None = Field(default=None, max_length=120)
    provider_payment_id: str | None = Field(default=None, max_length=120)
    provider_signature: str | None = Field(default=None, max_length=200)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    variant_id: UUID
    product_name: str
    sku: str
    size: str
    colour: str
    unit_price: Decimal
    tax_rate: Decimal = Decimal("0.0500")
    tax_amount: Decimal = Decimal("0.00")
    quantity: int
    line_total: Decimal
    image_url: str | None = None


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    provider: str
    provider_order_id: str | None
    provider_payment_id: str | None
    amount: Decimal
    currency: str
    status: str
    verified_at: datetime | None


class ShipmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    provider: str
    tracking_number: str | None
    courier_name: str | None
    status: str
    estimated_delivery_at: datetime | None


class OrderStatusHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    from_status: str | None
    to_status: str
    note: str | None
    created_at: datetime


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    order_number: str
    status: str
    payment_status: str
    payment_method: str
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    shipping_total: Decimal
    grand_total: Decimal
    created_at: datetime
    items: list[OrderItemRead]
    payment: PaymentRead | None = None
    shipment: ShipmentRead | None = None
    status_history: list[OrderStatusHistoryRead] = Field(default_factory=list)
    customer: dict | None = None
    shipping_address: dict | None = None
    refund_amount: Decimal = Decimal("0.00")


class RefundRequestCreate(BaseModel):
    reason: str = Field(min_length=5, max_length=500)
    amount: Decimal | None = Field(default=None, gt=0)


class RefundRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    payment_id: UUID
    provider_refund_id: str | None
    amount: Decimal
    reason: str
    status: str
    created_at: datetime


class AdminRefundUpdate(BaseModel):
    status: Literal["approved", "rejected"]
    reason: str | None = Field(default=None, max_length=500)


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: str | None = Field(default=None, max_length=140)
    body: str = Field(min_length=5, max_length=2000)


class ReviewRead(BaseModel):
    id: UUID
    author_name: str
    rating: int
    title: str | None
    body: str
    is_verified_purchase: bool
    created_at: datetime


class ProductReviewsSummary(BaseModel):
    product_slug: str
    average_rating: float
    total_reviews: int
    reviews: list[ReviewRead]


class AdminVariantInput(BaseModel):
    sku: str = Field(min_length=2, max_length=80)
    size: str = Field(min_length=1, max_length=30)
    colour: str = Field(min_length=1, max_length=60)
    colour_hex: str | None = Field(default=None, max_length=7)
    price_override: Decimal | None = None
    quantity: int = Field(default=10, ge=0)


class AdminVariantUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=2, max_length=80)
    size: str | None = Field(default=None, min_length=1, max_length=30)
    colour: str | None = Field(default=None, min_length=1, max_length=60)
    colour_hex: str | None = Field(default=None, max_length=7)
    price_override: Decimal | None = None
    clear_price_override: bool = False
    quantity: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class AdminProductCreate(BaseModel):
    category_slug: str = Field(min_length=1, max_length=140)
    collection_slug: str | None = None
    name: str = Field(min_length=2, max_length=180)
    slug: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=5)
    original_price: Decimal = Field(ge=0)
    selling_price: Decimal = Field(ge=0)
    image_url: str = Field(min_length=1)
    image_alt: str = Field(min_length=1, max_length=240)
    video_url: str | None = None
    is_featured: bool = False
    is_new_arrival: bool = True
    is_best_seller: bool = False
    variants: list[AdminVariantInput] = Field(min_length=1)


class AdminProductUpdate(BaseModel):
    category_slug: str | None = None
    collection_slug: str | None = None
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, min_length=5)
    original_price: Decimal | None = Field(default=None, ge=0)
    selling_price: Decimal | None = Field(default=None, ge=0)
    status: Literal["active", "draft", "archived"] | None = None
    is_featured: bool | None = None
    is_new_arrival: bool | None = None
    is_best_seller: bool | None = None


class AdminMediaCreate(BaseModel):
    media_type: Literal["image", "video"] = "image"
    url: str = Field(min_length=1)
    poster_url: str | None = None
    alt_text: str = Field(min_length=1, max_length=240)
    position: int = Field(default=0, ge=0)


class AdminMediaUpdate(BaseModel):
    media_type: Literal["image", "video"] | None = None
    url: str | None = Field(default=None, min_length=1)
    poster_url: str | None = None
    alt_text: str | None = Field(default=None, min_length=1, max_length=240)
    position: int | None = Field(default=None, ge=0)


class AdminCategoryInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=140)
    description: str | None = None
    tax_rate: Decimal = Field(default=Decimal("0.0500"), ge=0, le=Decimal("0.2800"))
    is_active: bool = True


class AdminCollectionInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=140)
    kicker: str | None = None
    description: str | None = None
    image_url: str | None = None
    is_active: bool = True


class AdminCouponInput(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    discount_type: Literal["percent", "flat"]
    discount_value: Decimal = Field(ge=0)
    minimum_order_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    maximum_discount: Decimal | None = Field(default=None, ge=0)
    usage_limit: int | None = Field(default=100, ge=1)
    per_user_limit: int | None = Field(default=None, ge=1)
    expires_days: int = Field(default=90, ge=1, le=730)
    is_active: bool = True


class AdminCouponRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    discount_type: str
    discount_value: Decimal
    minimum_order_value: Decimal
    maximum_discount: Decimal | None
    usage_limit: int | None
    per_user_limit: int | None
    usage_count: int
    starts_at: datetime
    expires_at: datetime
    is_active: bool


class AdminInventoryUpdate(BaseModel):
    quantity: int = Field(ge=0)
    low_stock_threshold: int | None = Field(default=None, ge=0)
    reason: str = Field(default="manual_adjustment", max_length=60)


class InventoryMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    variant_id: UUID
    change_amount: int
    reason: str
    reference_id: str | None
    actor_user_id: UUID | None
    created_at: datetime


class AdminOrderUpdate(BaseModel):
    status: Literal[
        "pending",
        "confirmed",
        "processing",
        "packed",
        "shipped",
        "out_for_delivery",
        "delivered",
        "cancelled",
        "return_requested",
        "returned",
        "refund_processing",
        "refunded",
    ] | None = None
    payment_status: Literal["pending", "paid", "cod_due", "cod_collected", "refunded", "failed"] | None = None
    courier_name: str | None = Field(default=None, max_length=120)
    tracking_number: str | None = Field(default=None, max_length=120)
    shipment_status: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=500)


class AdminDashboardRead(BaseModel):
    active_products: int
    total_customers: int
    low_stock_variants: int
    total_orders: int
    pending_orders: int
    delivered_orders: int
    paid_revenue: Decimal
    total_refunds: Decimal


class AdminAuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    admin_user_id: UUID
    action: str
    resource_type: str
    resource_id: str | None
    details: str | None
    created_at: datetime
