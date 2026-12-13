from fastapi.testclient import TestClient

from app.database.base import Base
from app.main import app


def test_health_endpoint(client) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_openapi_exposes_catalogue_routes() -> None:
    paths = app.openapi()["paths"]
    assert "/api/v1/categories" in paths
    assert "/api/v1/products" in paths
    assert "/api/v1/products/{slug}" in paths


def test_core_schema_tables_are_registered() -> None:
    expected = {
        "users",
        "roles",
        "categories",
        "products",
        "product_images",
        "product_variants",
        "inventory",
        "addresses",
        "carts",
        "cart_items",
        "coupons",
        "orders",
        "order_items",
        "payments",
        "refunds",
        "reviews",
        "shipments",
    }
    assert expected.issubset(Base.metadata.tables)
