from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    description: str | None
    tax_rate: Decimal = Decimal("0.0500")


class CollectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    kicker: str | None
    description: str | None
    image_url: str | None


class ProductImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    media_type: str = "image"
    url: str
    poster_url: str | None = None
    alt_text: str
    position: int


class VariantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    sku: str
    size: str
    colour: str
    colour_hex: str | None
    price_override: Decimal | None
    available_quantity: int = 0


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    brand: str
    description: str
    original_price: Decimal
    selling_price: Decimal
    is_featured: bool
    is_new_arrival: bool
    is_best_seller: bool
    category: CategoryRead
    collection: CollectionRead | None = None
    images: list[ProductImageRead]
    variants: list[VariantRead]
    created_at: datetime
    updated_at: datetime


class ProductList(BaseModel):
    items: list[ProductRead]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)
    pages: int = Field(ge=0)
