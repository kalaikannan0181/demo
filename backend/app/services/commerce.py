from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
import secrets
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models.catalog import Product, ProductImage, ProductVariant
from app.models.commerce import (
    Address,
    AdminNotification,
    Cart,
    CartItem,
    Coupon,
    CouponRedemption,
    Inventory,
    InventoryMovement,
    InventoryReservation,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Refund,
    Shipment,
    Wishlist,
    WishlistItem,
)
from app.models.identity import User
from app.schemas.commerce import (
    CartItemRead,
    CartRead,
    CheckoutPreviewResponse,
    CheckoutRequest,
    CouponValidateResponse,
    OrderRead,
    PaymentRead,
    RefundRead,
    ShipmentRead,
    WishlistItemRead,
    WishlistRead,
)
from app.services.catalog import serialize_product


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _unit_price(variant: ProductVariant) -> Decimal:
    return variant.price_override if variant.price_override is not None else variant.product.selling_price


def _product_tax_rate(product: Product) -> Decimal:
    if product.tax_rate_override is not None:
        return product.tax_rate_override
    if product.category and product.category.tax_rate is not None:
        return product.category.tax_rate
    return Decimal(str(settings.TAX_RATE))


def _available_stock(variant: ProductVariant) -> int:
    if not variant.inventory:
        return 0
    return max(0, variant.inventory.quantity - variant.inventory.reserved_quantity)


class CartService:
    def __init__(self, db: Session):
        self.db = db

    def get_cart(
        self,
        *,
        user: User | None = None,
        user_id: UUID | None = None,
        guest_token: str | None = None,
        create: bool = True,
    ) -> Cart | None:
        resolved_user_id = user.id if user else user_id
        query = (
            select(Cart)
            .execution_options(populate_existing=True)
            .options(
                selectinload(Cart.items)
                .selectinload(CartItem.variant)
                .selectinload(ProductVariant.product)
                .selectinload(Product.category),
                selectinload(Cart.items)
                .selectinload(CartItem.variant)
                .selectinload(ProductVariant.product)
                .selectinload(Product.images),
                selectinload(Cart.items)
                .selectinload(CartItem.variant)
                .selectinload(ProductVariant.inventory),
            )
        )
        cart: Cart | None = None
        if resolved_user_id:
            cart = self.db.scalar(query.where(Cart.user_id == resolved_user_id))
            if not cart and create:
                cart = Cart(user_id=resolved_user_id)
                self.db.add(cart)
                self.db.commit()
                cart = self.db.scalar(query.where(Cart.id == cart.id))
        elif guest_token:
            cart = self.db.scalar(query.where(Cart.guest_token == guest_token))
            if not cart and create:
                cart = Cart(guest_token=guest_token)
                self.db.add(cart)
                self.db.commit()
                cart = self.db.scalar(query.where(Cart.id == cart.id))
        elif create:
            token = secrets.token_urlsafe(24)
            cart = Cart(guest_token=token)
            self.db.add(cart)
            self.db.commit()
            cart = self.db.scalar(query.where(Cart.id == cart.id))
        return cart

    def add_item(self, cart: Cart, variant_id: UUID, quantity: int) -> CartRead:
        OrderService(self.db).release_expired_reservations()
        variant = self.db.scalar(
            select(ProductVariant)
            .options(selectinload(ProductVariant.inventory), selectinload(ProductVariant.product))
            .where(ProductVariant.id == variant_id, ProductVariant.is_active.is_(True))
        )
        if not variant or variant.product.status != "active":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saree variant not found")
        available = _available_stock(variant)
        existing = self.db.scalar(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.variant_id == variant_id)
        )
        desired = quantity + (existing.quantity if existing else 0)
        if desired > available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Only {available} piece(s) currently available in this drape",
            )
        if existing:
            existing.quantity = desired
        else:
            self.db.add(CartItem(cart_id=cart.id, variant_id=variant_id, quantity=quantity))
        self.db.commit()
        refreshed = self.get_cart(user_id=cart.user_id, guest_token=cart.guest_token, create=False)
        assert refreshed is not None
        return self.serialize(refreshed)

    def update_item(self, cart: Cart, item_id: UUID, quantity: int) -> CartRead:
        OrderService(self.db).release_expired_reservations()
        item = self.db.scalar(
            select(CartItem)
            .options(selectinload(CartItem.variant).selectinload(ProductVariant.inventory))
            .where(CartItem.id == item_id, CartItem.cart_id == cart.id)
        )
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
        if quantity <= 0:
            self.db.delete(item)
        else:
            available = _available_stock(item.variant)
            if quantity > available:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Only {available} piece(s) available",
                )
            item.quantity = quantity
        self.db.commit()
        refreshed = self.get_cart(user_id=cart.user_id, guest_token=cart.guest_token, create=False)
        assert refreshed is not None
        return self.serialize(refreshed)

    def remove_item(self, cart: Cart, item_id: UUID) -> CartRead:
        return self.update_item(cart, item_id, 0)

    def clear(self, cart: Cart) -> CartRead:
        for item in list(cart.items):
            self.db.delete(item)
        self.db.commit()
        refreshed = self.get_cart(user_id=cart.user_id, guest_token=cart.guest_token, create=False)
        assert refreshed is not None
        return self.serialize(refreshed)

    def merge_guest_into_user(self, user: User, guest_token: str | None, items: list[tuple[UUID, int]]) -> CartRead:
        OrderService(self.db).release_expired_reservations()
        user_cart = self.get_cart(user=user, guest_token=None, create=True)
        assert user_cart is not None
        to_merge: list[tuple[UUID, int]] = list(items)
        if guest_token:
            guest_cart = self.get_cart(user=None, guest_token=guest_token, create=False)
            if guest_cart:
                for g_item in list(guest_cart.items):
                    to_merge.append((g_item.variant_id, g_item.quantity))
                self.db.delete(guest_cart)
                self.db.flush()

        for variant_id, qty in to_merge:
            variant = self.db.scalar(
                select(ProductVariant)
                .options(selectinload(ProductVariant.inventory), selectinload(ProductVariant.product))
                .where(ProductVariant.id == variant_id, ProductVariant.is_active.is_(True))
            )
            if not variant or variant.product.status != "active":
                continue
            available = _available_stock(variant)
            if available <= 0:
                continue
            existing = self.db.scalar(
                select(CartItem).where(CartItem.cart_id == user_cart.id, CartItem.variant_id == variant_id)
            )
            if existing:
                existing.quantity = min(available, existing.quantity + qty)
            else:
                self.db.add(CartItem(cart_id=user_cart.id, variant_id=variant_id, quantity=min(available, qty)))
        self.db.commit()
        refreshed = self.get_cart(user=user, guest_token=None, create=True)
        assert refreshed is not None
        return self.serialize(refreshed)

    @staticmethod
    def serialize(cart: Cart) -> CartRead:
        serialized_items: list[CartItemRead] = []
        subtotal = Decimal("0.00")
        tax_total = Decimal("0.00")
        item_count = 0
        for item in cart.items:
            variant = item.variant
            product = variant.product
            unit_price = _unit_price(variant)
            line_total = _money(unit_price * item.quantity)
            rate = _product_tax_rate(product)
            tax_total += _money(line_total * rate)
            subtotal += line_total
            item_count += item.quantity
            primary_img = next((img for img in sorted(product.images, key=lambda i: i.position) if img.media_type == "image"), None)
            image_url = primary_img.url if primary_img else (product.images[0].url if product.images else "")
            serialized_items.append(
                CartItemRead(
                    id=item.id,
                    variant_id=variant.id,
                    product_id=product.id,
                    product_slug=product.slug,
                    product_name=product.name,
                    category_name=product.category.name,
                    image_url=image_url,
                    sku=variant.sku,
                    size=variant.size,
                    colour=variant.colour,
                    unit_price=unit_price,
                    original_price=product.original_price,
                    quantity=item.quantity,
                    line_total=line_total,
                    available_quantity=_available_stock(variant),
                )
            )
        shipping_total = (
            Decimal("0.00")
            if subtotal == 0 or subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD)
            else Decimal(settings.STANDARD_SHIPPING_FEE)
        )
        grand_total = _money(subtotal + tax_total + shipping_total)
        return CartRead(
            id=cart.id,
            items=serialized_items,
            item_count=item_count,
            subtotal=_money(subtotal),
            tax_total=_money(tax_total),
            shipping_total=_money(shipping_total),
            grand_total=grand_total,
        )


class WishlistService:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create(self, user: User) -> Wishlist:
        query = (
            select(Wishlist)
            .execution_options(populate_existing=True)
            .options(
                selectinload(Wishlist.items)
                .selectinload(WishlistItem.product)
                .selectinload(Product.category),
                selectinload(Wishlist.items)
                .selectinload(WishlistItem.product)
                .selectinload(Product.collection),
                selectinload(Wishlist.items)
                .selectinload(WishlistItem.product)
                .selectinload(Product.images),
                selectinload(Wishlist.items)
                .selectinload(WishlistItem.product)
                .selectinload(Product.variants)
                .selectinload(ProductVariant.inventory),
            )
        )
        wishlist = self.db.scalar(query.where(Wishlist.user_id == user.id))
        if not wishlist:
            wishlist = Wishlist(user_id=user.id)
            self.db.add(wishlist)
            self.db.commit()
            wishlist = self.db.scalar(query.where(Wishlist.id == wishlist.id))
            assert wishlist is not None
        return wishlist

    def add_product(self, user: User, *, product_id: UUID | None = None, product_slug: str | None = None) -> WishlistRead:
        product: Product | None = None
        if product_id:
            product = self.db.scalar(select(Product).where(Product.id == product_id, Product.status == "active"))
        elif product_slug:
            product = self.db.scalar(select(Product).where(Product.slug == product_slug, Product.status == "active"))
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saree not found")

        wishlist = self.get_or_create(user)
        existing = self.db.scalar(
            select(WishlistItem).where(
                WishlistItem.wishlist_id == wishlist.id, WishlistItem.product_id == product.id
            )
        )
        if not existing:
            self.db.add(WishlistItem(wishlist_id=wishlist.id, product_id=product.id))
            self.db.commit()
        return self.serialize(self.get_or_create(user))

    def remove_product(self, user: User, product_ref: str) -> WishlistRead:
        wishlist = self.get_or_create(user)
        product: Product | None = None
        try:
            pid = UUID(product_ref)
            product = self.db.scalar(select(Product).where(Product.id == pid))
        except ValueError:
            product = self.db.scalar(select(Product).where(Product.slug == product_ref))
        if product:
            item = self.db.scalar(
                select(WishlistItem).where(
                    WishlistItem.wishlist_id == wishlist.id, WishlistItem.product_id == product.id
                )
            )
            if item:
                self.db.delete(item)
                self.db.commit()
        return self.serialize(self.get_or_create(user))

    @staticmethod
    def serialize(wishlist: Wishlist) -> WishlistRead:
        return WishlistRead(
            id=wishlist.id,
            items=[
                WishlistItemRead(
                    id=item.id,
                    product=serialize_product(item.product),
                    created_at=item.created_at,
                )
                for item in wishlist.items
                if item.product.status == "active"
            ],
        )


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def validate_coupon(
        self, code: str, subtotal: Decimal, *, user_id: UUID | None = None
    ) -> CouponValidateResponse:
        normalized = code.strip().upper()
        coupon = self.db.scalar(select(Coupon).where(Coupon.code == normalized))
        now = datetime.now(UTC)
        if not coupon or not coupon.is_active:
            return CouponValidateResponse(
                valid=False, code=normalized, discount_amount=Decimal("0.00"), message="Invalid coupon code"
            )
        starts_at = coupon.starts_at if coupon.starts_at.tzinfo else coupon.starts_at.replace(tzinfo=UTC)
        expires_at = coupon.expires_at if coupon.expires_at.tzinfo else coupon.expires_at.replace(tzinfo=UTC)
        if now < starts_at or now > expires_at:
            return CouponValidateResponse(
                valid=False, code=normalized, discount_amount=Decimal("0.00"), message="This coupon has expired"
            )
        if coupon.usage_limit is not None and coupon.usage_count >= coupon.usage_limit:
            return CouponValidateResponse(
                valid=False, code=normalized, discount_amount=Decimal("0.00"), message="Coupon redemption limit reached"
            )
        if user_id and coupon.per_user_limit is not None:
            user_uses = (
                self.db.scalar(
                    select(func.count(CouponRedemption.id)).where(
                        CouponRedemption.coupon_id == coupon.id, CouponRedemption.user_id == user_id
                    )
                )
                or 0
            )
            if user_uses >= coupon.per_user_limit:
                return CouponValidateResponse(
                    valid=False,
                    code=normalized,
                    discount_amount=Decimal("0.00"),
                    message="You have already reached the usage limit for this coupon",
                )
        if subtotal < coupon.minimum_order_value:
            return CouponValidateResponse(
                valid=False,
                code=normalized,
                discount_amount=Decimal("0.00"),
                message=f"Minimum order of ₹{int(coupon.minimum_order_value):,} required",
            )
        if coupon.discount_type == "percent":
            discount = _money(subtotal * (coupon.discount_value / Decimal("100")))
        else:
            discount = _money(coupon.discount_value)
        if coupon.maximum_discount is not None:
            discount = min(discount, coupon.maximum_discount)
        discount = min(discount, subtotal)
        return CouponValidateResponse(
            valid=True,
            code=normalized,
            discount_amount=_money(discount),
            message=f"Saved ₹{int(discount):,} with {normalized}",
        )

    def preview_checkout(self, user: User, coupon_code: str | None = None) -> CheckoutPreviewResponse:
        cart = CartService(self.db).get_cart(user=user, guest_token=None, create=False)
        if not cart or not cart.items:
            return CheckoutPreviewResponse(
                subtotal=Decimal("0.00"),
                discount_total=Decimal("0.00"),
                tax_total=Decimal("0.00"),
                shipping_total=Decimal("0.00"),
                grand_total=Decimal("0.00"),
            )
        subtotal = Decimal("0.00")
        raw_lines: list[tuple[Decimal, Decimal]] = []
        for item in cart.items:
            variant = item.variant
            unit_price = _unit_price(variant)
            line_total = _money(unit_price * item.quantity)
            rate = _product_tax_rate(variant.product)
            subtotal += line_total
            raw_lines.append((line_total, rate))

        discount_total = Decimal("0.00")
        coupon_valid = False
        applied_code: str | None = None
        coupon_message: str | None = None
        if coupon_code and coupon_code.strip():
            validation = self.validate_coupon(coupon_code, subtotal, user_id=user.id)
            coupon_valid = validation.valid
            applied_code = validation.code if validation.valid else None
            coupon_message = validation.message
            if validation.valid:
                discount_total = validation.discount_amount

        discount_ratio = (subtotal - discount_total) / subtotal if subtotal > 0 else Decimal("1")
        tax_total = Decimal("0.00")
        for line_total, rate in raw_lines:
            tax_total += _money(line_total * discount_ratio * rate)

        shipping_total = (
            Decimal("0.00")
            if subtotal == 0 or subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD)
            else Decimal(settings.STANDARD_SHIPPING_FEE)
        )
        grand_total = _money(max(Decimal("0.00"), subtotal - discount_total) + tax_total + shipping_total)
        return CheckoutPreviewResponse(
            subtotal=_money(subtotal),
            discount_total=_money(discount_total),
            tax_total=_money(tax_total),
            shipping_total=_money(shipping_total),
            grand_total=grand_total,
            coupon_valid=coupon_valid,
            coupon_code=applied_code,
            coupon_message=coupon_message,
        )

    def release_expired_reservations(self) -> int:
        now = datetime.now(UTC)
        expired = self.db.scalars(
            select(InventoryReservation)
            .where(InventoryReservation.status == "active", InventoryReservation.expires_at <= now)
            .order_by(InventoryReservation.variant_id.asc())
        ).all()
        released_count = 0
        for reservation in expired:
            inventory = self.db.scalar(
                select(Inventory).where(Inventory.variant_id == reservation.variant_id).with_for_update()
            )
            if inventory:
                inventory.reserved_quantity = max(0, inventory.reserved_quantity - reservation.quantity)
                inventory.version += 1
                self.db.add(
                    InventoryMovement(
                        variant_id=reservation.variant_id,
                        change_amount=reservation.quantity,
                        reason="reservation_expired",
                        reference_id=str(reservation.order_id),
                    )
                )
            reservation.status = "expired"
            released_count += 1
        if released_count:
            self.db.flush()
        return released_count

    def checkout(self, user: User, data: CheckoutRequest, idempotency_key: str) -> OrderRead:
        existing_order = self.db.scalar(
            self._order_query().where(Order.idempotency_key == idempotency_key, Order.user_id == user.id)
        )
        if existing_order:
            return self.serialize_order(existing_order)

        cart = CartService(self.db).get_cart(user=user, guest_token=None, create=False)
        if not cart or not cart.items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your shopping bag is empty")

        address: Address | None = None
        if data.address_id:
            address = self.db.scalar(
                select(Address).where(Address.id == data.address_id, Address.user_id == user.id)
            )
            if not address:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery address not found")
        elif data.shipping_address:
            address = Address(user_id=user.id, **data.shipping_address.model_dump())
            self.db.add(address)
            self.db.flush()
        else:
            address = self.db.scalar(
                select(Address).where(Address.user_id == user.id).order_by(Address.is_default.desc())
            )
            if not address:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Select or add a delivery address to place your order",
                )

        self.release_expired_reservations()

        subtotal = Decimal("0.00")
        raw_items: list[tuple[ProductVariant, int, Decimal, Decimal, Decimal]] = []
        for item in sorted(cart.items, key=lambda entry: str(entry.variant_id)):
            variant = item.variant
            if not variant.is_active or variant.product.status != "active":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"{variant.product.name} is no longer available",
                )
            inventory = self.db.scalar(
                select(Inventory).where(Inventory.variant_id == variant.id).with_for_update()
            )
            available = (inventory.quantity - inventory.reserved_quantity) if inventory else 0
            if item.quantity > available or not inventory:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient stock for {variant.product.name} ({variant.size})",
                )
            inventory.reserved_quantity += item.quantity
            inventory.version += 1
            self.db.add(
                InventoryMovement(
                    variant_id=variant.id,
                    change_amount=-item.quantity,
                    reason="checkout_reserve",
                    reference_id=idempotency_key,
                    actor_user_id=user.id,
                )
            )
            unit_price = _unit_price(variant)
            line_total = _money(unit_price * item.quantity)
            rate = _product_tax_rate(variant.product)
            subtotal += line_total
            raw_items.append((variant, item.quantity, unit_price, line_total, rate))

        discount_total = Decimal("0.00")
        coupon: Coupon | None = None
        if data.coupon_code and data.coupon_code.strip():
            validation = self.validate_coupon(data.coupon_code, subtotal, user_id=user.id)
            if not validation.valid:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=validation.message)
            discount_total = validation.discount_amount
            coupon = self.db.scalar(select(Coupon).where(Coupon.code == validation.code))
            if coupon:
                coupon.usage_count += 1

        discount_ratio = (subtotal - discount_total) / subtotal if subtotal > 0 else Decimal("1")
        tax_total = Decimal("0.00")
        order_items: list[OrderItem] = []
        for variant, qty, unit_price, line_total, rate in raw_items:
            item_tax = _money(line_total * discount_ratio * rate)
            tax_total += item_tax
            order_items.append(
                OrderItem(
                    product_id=variant.product_id,
                    variant_id=variant.id,
                    product_name=variant.product.name,
                    sku=variant.sku,
                    size=variant.size,
                    colour=variant.colour,
                    unit_price=unit_price,
                    tax_rate=rate,
                    tax_amount=item_tax,
                    quantity=qty,
                    line_total=line_total,
                )
            )

        shipping_total = (
            Decimal("0.00")
            if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD)
            else Decimal(settings.STANDARD_SHIPPING_FEE)
        )
        grand_total = _money(max(Decimal("0.00"), subtotal - discount_total) + tax_total + shipping_total)

        order_number = f"VAEL-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        is_cod = data.payment_method == "cod"
        initial_status = "confirmed" if is_cod else "pending"
        order = Order(
            order_number=order_number,
            user_id=user.id,
            address_id=address.id,
            coupon_id=coupon.id if coupon else None,
            status=initial_status,
            payment_status="cod_due" if is_cod else "pending",
            payment_method=data.payment_method,
            subtotal=_money(subtotal),
            discount_total=_money(discount_total),
            tax_total=_money(tax_total),
            shipping_total=_money(shipping_total),
            grand_total=grand_total,
            idempotency_key=idempotency_key,
            items=order_items,
        )
        self.db.add(order)
        self.db.flush()

        reservation_expiry = (
            datetime.now(UTC) + timedelta(days=30)
            if is_cod
            else datetime.now(UTC) + timedelta(minutes=15)
        )
        for variant, qty, _u, _l, _r in raw_items:
            self.db.add(
                InventoryReservation(
                    order_id=order.id,
                    variant_id=variant.id,
                    quantity=qty,
                    status="confirmed" if is_cod else "active",
                    expires_at=reservation_expiry,
                )
            )

        if coupon:
            self.db.add(CouponRedemption(coupon_id=coupon.id, user_id=user.id, order_id=order.id))

        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status=initial_status,
                note=f"Order created via {data.payment_method}",
                actor_user_id=user.id,
            )
        )

        self.db.add(
            Payment(
                order_id=order.id,
                provider="cod" if is_cod else "razorpay",
                provider_order_id=None,
                amount=grand_total,
                currency="INR",
                status="pending",
            )
        )
        self.db.add(
            Shipment(
                order_id=order.id,
                provider="manual",
                courier_name=None,
                status="confirmed" if is_cod else "awaiting_payment",
                estimated_delivery_at=None,
            )
        )

        for item in list(cart.items):
            self.db.delete(item)

        if is_cod:
            self._create_order_notification_once(order, user_name=user.full_name)

        self.db.commit()
        created = self.db.scalar(self._order_query().where(Order.id == order.id))
        assert created is not None
        return self.serialize_order(created)

    def verify_payment(
        self,
        user: User,
        order_number: str,
        provider_payment_id: str | None,
        *,
        provider_order_id: str | None = None,
    ) -> OrderRead:
        order = self.db.scalar(
            self._order_query().where(Order.order_number == order_number, Order.user_id == user.id)
        )
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if order.payment_status == "paid":
            return self.serialize_order(order)
        if order.status == "cancelled":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order has been cancelled")

        self.mark_order_paid(
            order,
            provider_payment_id=provider_payment_id or f"pay_rzp_{secrets.token_hex(6)}",
            provider_order_id=provider_order_id,
            actor_user_id=user.id,
        )
        refreshed = self.db.scalar(self._order_query().where(Order.id == order.id))
        assert refreshed is not None
        return self.serialize_order(refreshed)

    def mark_order_paid(
        self,
        order: Order,
        *,
        provider_payment_id: str,
        provider_order_id: str | None = None,
        actor_user_id: UUID | None = None,
    ) -> None:
        if order.payment_status == "paid":
            return
        for item in sorted(order.items, key=lambda entry: str(entry.variant_id or entry.id)):
            inventory = self.db.scalar(
                select(Inventory).where(Inventory.variant_id == item.variant_id).with_for_update()
            )
            if not inventory:
                continue
            reservation = self.db.scalar(
                select(InventoryReservation)
                .where(
                    InventoryReservation.order_id == order.id,
                    InventoryReservation.variant_id == item.variant_id,
                )
                .with_for_update()
            )
            if reservation:
                if reservation.status == "committed":
                    continue
                if reservation.status == "active":
                    inventory.reserved_quantity = max(0, inventory.reserved_quantity - reservation.quantity)
                else:
                    # Reservation was released or expired (e.g. payment retry or late webhook):
                    # verify unreserved physical stock is still available before committing.
                    available = inventory.quantity - inventory.reserved_quantity
                    if available < item.quantity:
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail=f"Insufficient stock to confirm {item.product_name} ({item.size})",
                        )
                reservation.status = "committed"
            else:
                inventory.reserved_quantity = max(0, inventory.reserved_quantity - item.quantity)

            if inventory.quantity < item.quantity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient stock to confirm {item.product_name} ({item.size})",
                )
            inventory.quantity -= item.quantity
            inventory.version += 1
            self.db.add(
                InventoryMovement(
                    variant_id=item.variant_id,
                    change_amount=-item.quantity,
                    reason="payment_captured",
                    reference_id=order.order_number,
                    actor_user_id=actor_user_id,
                )
            )

        payment = order.payments[0] if order.payments else None
        if payment:
            if provider_order_id:
                payment.provider_order_id = provider_order_id
            payment.provider_payment_id = provider_payment_id
            payment.status = "captured"
            payment.verified_at = datetime.now(UTC)

        prev_status = order.status
        order.payment_status = "paid"
        order.status = "confirmed"
        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev_status,
                to_status="confirmed",
                note="Payment captured and verified",
                actor_user_id=actor_user_id,
            )
        )
        if order.shipment:
            order.shipment.status = "preparing"
        customer = self.db.scalar(select(User).where(User.id == order.user_id))
        self._create_order_notification_once(order, user_name=customer.full_name if customer else "Customer")
        self.db.commit()

    def _create_order_notification_once(self, order: Order, *, user_name: str) -> None:
        existing = self.db.scalar(
            select(AdminNotification.id).where(
                AdminNotification.category == "order",
                AdminNotification.resource_id == order.order_number,
            )
        )
        if existing:
            return
        total_qty = sum(i.quantity for i in order.items)
        lead_item = order.items[0].product_name if order.items else "VAEL Saree"
        extra = f" + {len(order.items) - 1} more" if len(order.items) > 1 else ""
        self.db.add(
            AdminNotification(
                category="order",
                title=f"NEW ORDER RECEIVED · {order.order_number}",
                message=f"{user_name} · {lead_item}{extra} (Qty {total_qty}) · ₹{order.grand_total} · {order.payment_method.upper()} · {order.status.title()}",
                resource_id=order.order_number,
            )
        )

    def build_admin_order_event(self, order: OrderRead, event_type: str = "admin.new_order") -> dict:
        user = self.db.scalar(select(User).join(Order, Order.user_id == User.id).where(Order.order_number == order.order_number))
        total_qty = sum(i.quantity for i in order.items)
        lead_item = order.items[0].product_name if order.items else "VAEL Saree"
        return {
            "type": event_type,
            "order_number": order.order_number,
            "customer_name": user.full_name if user else "Customer",
            "product_name": f"{lead_item} (+{len(order.items) - 1} more)" if len(order.items) > 1 else lead_item,
            "quantity": total_qty,
            "amount": float(order.grand_total),
            "payment_method": order.payment_method,
            "status": order.status,
        }

    def mark_payment_failed(self, user: User, order_number: str, reason: str = "Payment failed or cancelled") -> OrderRead:
        order = self.db.scalar(
            self._order_query().where(Order.order_number == order_number, Order.user_id == user.id)
        )
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if order.payment_status == "paid":
            return self.serialize_order(order)
        for item in sorted(order.items, key=lambda entry: str(entry.variant_id or entry.id)):
            if not item.variant_id:
                continue
            reservation = self.db.scalar(
                select(InventoryReservation)
                .where(
                    InventoryReservation.order_id == order.id,
                    InventoryReservation.variant_id == item.variant_id,
                )
                .with_for_update()
            )
            if reservation and reservation.status == "active":
                inventory = self.db.scalar(
                    select(Inventory).where(Inventory.variant_id == item.variant_id).with_for_update()
                )
                if inventory:
                    inventory.reserved_quantity = max(0, inventory.reserved_quantity - reservation.quantity)
                    inventory.version += 1
                    self.db.add(
                        InventoryMovement(
                            variant_id=item.variant_id,
                            change_amount=reservation.quantity,
                            reason="payment_failed_release",
                            reference_id=order.order_number,
                            actor_user_id=user.id,
                        )
                    )
                reservation.status = "released"

        order.payment_status = "failed"
        payment = order.payments[0] if order.payments else None
        if payment:
            payment.status = "failed"
            payment.failure_reason = reason[:240]
        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=order.status,
                to_status=order.status,
                note=f"Payment failure recorded: {reason[:120]}",
                actor_user_id=user.id,
            )
        )
        self.db.add(
            AdminNotification(
                category="payment",
                title=f"Payment failed · {order.order_number}",
                message=f"{user.full_name} · ₹{order.grand_total} · {reason[:140]}",
                resource_id=order.order_number,
            )
        )
        self.db.commit()
        refreshed = self.db.scalar(self._order_query().where(Order.id == order.id))
        assert refreshed is not None
        return self.serialize_order(refreshed)

    def cancel_order(self, user: User, order_number: str) -> OrderRead:
        order = self.db.scalar(
            self._order_query().where(Order.order_number == order_number, Order.user_id == user.id)
        )
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if order.status in {"shipped", "out_for_delivery", "delivered", "cancelled"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot cancel an order that is already {order.status}",
            )

        was_paid = order.payment_status == "paid"
        for item in sorted(order.items, key=lambda entry: str(entry.variant_id or entry.id)):
            inventory = self.db.scalar(
                select(Inventory).where(Inventory.variant_id == item.variant_id).with_for_update()
            )
            if not inventory:
                continue
            reservation = self.db.scalar(
                select(InventoryReservation)
                .where(
                    InventoryReservation.order_id == order.id,
                    InventoryReservation.variant_id == item.variant_id,
                )
                .with_for_update()
            )
            if was_paid:
                inventory.quantity += item.quantity
                inventory.version += 1
                if reservation and reservation.status != "released":
                    reservation.status = "released"
                self.db.add(
                    InventoryMovement(
                        variant_id=item.variant_id,
                        change_amount=item.quantity,
                        reason="order_cancelled",
                        reference_id=order.order_number,
                        actor_user_id=user.id,
                    )
                )
            elif reservation:
                if reservation.status in {"active", "confirmed"}:
                    inventory.reserved_quantity = max(0, inventory.reserved_quantity - reservation.quantity)
                    inventory.version += 1
                    reservation.status = "released"
                    self.db.add(
                        InventoryMovement(
                            variant_id=item.variant_id,
                            change_amount=reservation.quantity,
                            reason="order_cancelled",
                            reference_id=order.order_number,
                            actor_user_id=user.id,
                        )
                    )
            else:
                inventory.reserved_quantity = max(0, inventory.reserved_quantity - item.quantity)
                inventory.version += 1
                self.db.add(
                    InventoryMovement(
                        variant_id=item.variant_id,
                        change_amount=item.quantity,
                        reason="order_cancelled",
                        reference_id=order.order_number,
                        actor_user_id=user.id,
                    )
                )

        prev = order.status
        order.status = "cancelled"
        if was_paid:
            order.payment_status = "refunded"
        if order.shipment:
            order.shipment.status = "cancelled"
        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev,
                to_status="cancelled",
                note="Cancelled by customer",
                actor_user_id=user.id,
            )
        )
        self.db.commit()
        refreshed = self.db.scalar(self._order_query().where(Order.id == order.id))
        assert refreshed is not None
        return self.serialize_order(refreshed)

    def request_return(self, user: User, order_number: str) -> OrderRead:
        order = self.db.scalar(
            self._order_query().where(Order.order_number == order_number, Order.user_id == user.id)
        )
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        if order.status != "delivered":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Returns can only be requested after delivery",
            )
        order.status = "return_requested"
        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status="delivered",
                to_status="return_requested",
                note="Return requested by customer",
                actor_user_id=user.id,
            )
        )
        self.db.commit()
        refreshed = self.db.scalar(self._order_query().where(Order.id == order.id))
        assert refreshed is not None
        return self.serialize_order(refreshed)

    def request_refund(
        self, user: User, order_number: str, reason: str, amount: Decimal | None
    ) -> RefundRead:
        order = self.db.scalar(
            self._order_query().where(Order.order_number == order_number, Order.user_id == user.id)
        )
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        payment = order.payments[0] if order.payments else None
        if not payment or payment.status != "captured":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only captured payments are eligible for a refund request",
            )
        refund_amount = min(amount, payment.amount) if amount else payment.amount
        refund = Refund(
            payment_id=payment.id,
            amount=_money(refund_amount),
            reason=reason.strip(),
            status="requested",
        )
        self.db.add(refund)
        self.db.add(
            AdminNotification(
                category="refund",
                title=f"Refund requested on {order_number}",
                message=f"Amount ₹{_money(refund_amount)} — {reason.strip()[:120]}",
                resource_id=order_number,
            )
        )
        self.db.commit()
        self.db.refresh(refund)
        return RefundRead.model_validate(refund)

    def list_orders(self, user: User) -> list[OrderRead]:
        orders = self.db.scalars(
            self._order_query().where(Order.user_id == user.id).order_by(Order.created_at.desc())
        ).unique()
        return [self.serialize_order(o) for o in orders]

    def get_order(self, user: User, order_number: str) -> OrderRead:
        order = self.db.scalar(
            self._order_query().where(Order.order_number == order_number, Order.user_id == user.id)
        )
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        return self.serialize_order(order)

    @staticmethod
    def _order_query():
        return (
            select(Order)
            .execution_options(populate_existing=True)
            .options(
                selectinload(Order.items),
                selectinload(Order.payments),
                selectinload(Order.shipment),
                selectinload(Order.status_history),
            )
        )

    def serialize_order(self, order: Order, *, include_admin_details: bool = False) -> OrderRead:
        payload = OrderRead.model_validate(order)
        payload.payment = PaymentRead.model_validate(order.payments[0]) if order.payments else None
        payload.shipment = ShipmentRead.model_validate(order.shipment) if order.shipment else None
        if getattr(self, "db", None) is not None:
            product_ids = [item.product_id for item in order.items]
            if product_ids:
                imgs = list(
                    self.db.scalars(
                        select(ProductImage)
                        .where(ProductImage.product_id.in_(product_ids), ProductImage.media_type == "image")
                        .order_by(ProductImage.position)
                    )
                )
                first_img: dict[UUID, str] = {}
                for img in imgs:
                    if img.product_id not in first_img:
                        first_img[img.product_id] = img.url
                for item_out in payload.items:
                    item_out.image_url = first_img.get(item_out.product_id)
            addr = self.db.scalar(select(Address).where(Address.id == order.address_id))
            if addr:
                payload.shipping_address = {
                    "full_name": addr.full_name,
                    "phone": addr.phone,
                    "line1": addr.line1,
                    "line2": addr.line2,
                    "city": addr.city,
                    "state": addr.state,
                    "postal_code": addr.postal_code,
                    "country": "India",
                }
            if include_admin_details:
                cust = self.db.scalar(select(User).where(User.id == order.user_id))
                if cust:
                    payload.customer = {
                        "id": str(cust.id),
                        "full_name": cust.full_name,
                        "email": cust.email,
                        "phone": cust.phone,
                        "is_verified": cust.is_verified,
                        "is_mobile_verified": cust.is_mobile_verified,
                    }
                if payload.payment:
                    refunded = self.db.scalar(
                        select(func.coalesce(func.sum(Refund.amount), 0)).where(
                            Refund.payment_id == payload.payment.id, Refund.status == "processed"
                        )
                    ) or Decimal("0.00")
                    payload.refund_amount = Decimal(str(refunded))
        return payload
