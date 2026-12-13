"""Controlled, idempotent catalogue seeding CLI for VAEL production & staging databases.

Usage:
    python -m app.scripts.seed_catalog
"""
from __future__ import annotations

from sqlalchemy import func, select

from app.core.config import settings
from app.database.session import SessionLocal, is_sqlite
from app.models.catalog import Category, Collection, Product, ProductImage, ProductVariant
from app.models.identity import Role
from app.services.seed import seed_catalog


def run_seed() -> dict[str, int]:
    if is_sqlite and settings.APP_ENV == "production":
        raise RuntimeError("Refusing to seed SQLite in production APP_ENV.")
    with SessionLocal() as db:
        seed_catalog(db)
        counts = {
            "roles": int(db.scalar(select(func.count(Role.id))) or 0),
            "categories": int(db.scalar(select(func.count(Category.id))) or 0),
            "collections": int(db.scalar(select(func.count(Collection.id))) or 0),
            "products": int(db.scalar(select(func.count(Product.id))) or 0),
            "variants": int(db.scalar(select(func.count(ProductVariant.id))) or 0),
            "media_assets": int(db.scalar(select(func.count(ProductImage.id))) or 0),
        }
    return counts


def main() -> None:
    counts = run_seed()
    print(
        "VAEL catalog seed complete (idempotent, existing admin edits preserved): "
        + ", ".join(f"{k}={v}" for k, v in counts.items())
    )


if __name__ == "__main__":
    main()
