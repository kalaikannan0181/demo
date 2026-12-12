from app.models.catalog import Product
from app.schemas.catalog import ProductImageRead, ProductRead, VariantRead


def serialize_product(product: Product) -> ProductRead:
    payload = ProductRead.model_validate(product)
    payload.images = [
        ProductImageRead.model_validate(img)
        for img in sorted(product.images, key=lambda item: item.position)
    ]
    payload.variants = [
        VariantRead(
            id=variant.id,
            sku=variant.sku,
            size=variant.size,
            colour=variant.colour,
            colour_hex=variant.colour_hex,
            price_override=variant.price_override,
            available_quantity=max(
                0,
                (variant.inventory.quantity - variant.inventory.reserved_quantity)
                if variant.inventory
                else 0,
            ),
        )
        for variant in product.variants
        if variant.is_active
    ]
    return payload
