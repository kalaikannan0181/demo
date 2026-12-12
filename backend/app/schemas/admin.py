from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PriceHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    product_name: str | None = None
    previous_original_price: Decimal
    new_original_price: Decimal
    previous_selling_price: Decimal
    new_selling_price: Decimal
    reason: str | None
    admin_user_id: UUID | None
    admin_email: str | None = None
    created_at: datetime


class BulkPriceAdjustRequest(BaseModel):
    product_ids: list[UUID] = Field(min_length=1)
    adjustment_type: Literal["percent_discount", "fixed_discount", "percent_increase"]
    value: Decimal = Field(gt=0)
    reason: str = Field(default="Bulk promotional adjustment", max_length=240)


class ProductPriceUpdateRequest(BaseModel):
    original_price: Decimal = Field(ge=0)
    selling_price: Decimal = Field(ge=0)
    reason: str = Field(default="Manual price update", max_length=240)


class HomepageBlockInput(BaseModel):
    section_key: str = Field(min_length=2, max_length=60)
    eyebrow: str | None = Field(default=None, max_length=120)
    title: str = Field(min_length=2, max_length=200)
    subtitle: str | None = None
    cta_label: str | None = Field(default=None, max_length=80)
    cta_url: str | None = Field(default=None, max_length=240)
    media_url: str | None = None
    media_type: Literal["image", "video"] = "image"
    display_order: int = 0
    is_published: bool = True


class HomepageBlockRead(HomepageBlockInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    updated_at: datetime


class StoreSettingUpdate(BaseModel):
    value: str
    category: str | None = None
    description: str | None = None


class StoreSettingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    key: str
    value: str
    category: str
    description: str | None
    updated_at: datetime


class AdminNotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: str
    title: str
    message: str
    resource_id: str | None
    is_read: bool
    created_at: datetime


class CustomerNoteCreate(BaseModel):
    note: str = Field(min_length=2, max_length=2000)


class CustomerNoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    author_admin_id: UUID | None
    note: str
    created_at: datetime


class AdminCustomerSummary(BaseModel):
    id: UUID
    full_name: str
    email: EmailStr
    phone: str | None
    is_active: bool
    is_verified: bool
    is_mobile_verified: bool
    suspended_reason: str | None
    roles: list[str]
    total_orders: int
    total_spent: Decimal
    last_order_at: datetime | None
    created_at: datetime


class CustomerSuspendRequest(BaseModel):
    is_active: bool
    reason: str | None = Field(default=None, max_length=240)


class StaffCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=24)
    password: str = Field(min_length=10, max_length=128)
    roles: list[str] = Field(min_length=1)


class StaffRolesUpdateRequest(BaseModel):
    roles: list[str] = Field(min_length=1)


class AdminReviewModerationRequest(BaseModel):
    is_approved: bool | None = None
    admin_reply: str | None = Field(default=None, max_length=1000)


class AdminReviewRead(BaseModel):
    id: UUID
    product_slug: str
    product_name: str
    author_name: str
    author_email: str
    rating: int
    title: str | None
    body: str
    is_verified_purchase: bool
    is_approved: bool
    admin_reply: str | None
    created_at: datetime
