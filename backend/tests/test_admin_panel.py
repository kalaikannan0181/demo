from sqlalchemy import select

from app.core.config import settings
from app.models.commerce import AdminNotification
from app.models.identity import Role, User
from app.services.seed import seed_catalog


def csrf_headers(client) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("vael_csrf")}


def _register_and_grant(client, db, email: str, role_names: list[str], password: str = "AtelierRole2026!") -> User:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": email.split("@")[0].title(),
            "email": email,
            "phone": "+9198" + str(abs(hash(email)) % 100000000).zfill(8),
            "password": password,
            "confirm_password": password,
        },
    )
    assert res.status_code == 201
    user = db.scalar(select(User).where(User.email == email))
    assert user is not None
    roles = list(db.scalars(select(Role).where(Role.name.in_(role_names))))
    assert len(roles) == len(role_names)
    user.roles = roles
    db.commit()
    return user


def test_rbac_role_isolation(client, db) -> None:
    seed_catalog(db)

    # 1. Ordinary customer rejected everywhere in /admin
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Regular Shopper",
            "email": "shopper@example.com",
            "phone": "+919876540001",
            "password": "ShopperPass2026!",
            "confirm_password": "ShopperPass2026!",
        },
    )
    assert client.get("/api/v1/admin/analytics").status_code == 403
    assert client.get("/api/v1/admin/staff").status_code == 403
    assert client.get("/api/v1/admin/settings").status_code == 403

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    # 2. Inventory manager cannot create staff or edit store settings or adjust prices
    _register_and_grant(client, db, "inv@example.com", ["inventory_manager"])
    assert client.get("/api/v1/admin/inventory").status_code == 200
    assert client.get("/api/v1/admin/inventory/export").status_code == 200
    assert client.get("/api/v1/admin/staff").status_code == 403
    assert (
        client.put(
            "/api/v1/admin/settings/store_name",
            headers=csrf_headers(client),
            json={"value": "Hacked"},
        ).status_code
        == 403
    )

    product = client.get("/api/v1/products").json()["items"][0]
    assert (
        client.patch(
            f"/api/v1/admin/products/{product['id']}/price",
            headers=csrf_headers(client),
            json={"original_price": 40000, "selling_price": 30000, "reason": "Test"},
        ).status_code
        == 403
    )


def test_admin_pricing_media_customers_homepage_staff_and_reports(client, db, monkeypatch) -> None:
    seed_catalog(db)
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "super_secret_rzp_key")

    # Seed an admin/super_admin user and a regular customer
    customer = _register_and_grant(client, db, "buyer@example.com", ["customer"])
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    _register_and_grant(client, db, "exec@example.com", ["super_admin"])

    products = client.get("/api/v1/products").json()["items"]
    target = products[0]
    target_id = target["id"]

    # Price management & PriceHistory
    p_res = client.patch(
        f"/api/v1/admin/products/{target_id}/price",
        headers=csrf_headers(client),
        json={"original_price": 42000, "selling_price": 34500, "reason": "Zari festival edit"},
    )
    assert p_res.status_code == 200
    assert float(p_res.json()["selling_price"]) == 34500.0

    bulk_res = client.post(
        "/api/v1/admin/pricing/bulk",
        headers=csrf_headers(client),
        json={
            "product_ids": [target_id, products[1]["id"]],
            "adjustment_type": "percent_discount",
            "value": 10,
            "reason": "Bridal trunk discount",
        },
    )
    assert bulk_res.status_code == 200

    history = client.get("/api/v1/admin/price-history").json()
    assert len(history) >= 3
    assert any(h["reason"] == "Zari festival edit" for h in history)

    # Duplicate product & Image Studio
    dup = client.post(f"/api/v1/admin/products/{target_id}/duplicate", headers=csrf_headers(client))
    assert dup.status_code == 201
    assert "(Copy)" in dup.json()["name"]

    studio = client.get("/api/v1/admin/product-images")
    assert studio.status_code == 200
    assert len(studio.json()) >= 12
    media_id = studio.json()[0]["id"]
    assert (
        client.post(f"/api/v1/admin/product-images/{media_id}/set-primary", headers=csrf_headers(client)).status_code
        == 200
    )

    # Customers summary, detail, note, suspend/reactivate
    cust_summary = client.get("/api/v1/admin/customers/summary?q=buyer@example.com")
    assert cust_summary.status_code == 200
    assert len(cust_summary.json()) == 1

    note_res = client.post(
        f"/api/v1/admin/customers/{customer.id}/notes",
        headers=csrf_headers(client),
        json={"note": "VIP bridal appointment requested"},
    )
    assert note_res.status_code == 201

    susp = client.patch(
        f"/api/v1/admin/customers/{customer.id}/status",
        headers=csrf_headers(client),
        json={"is_active": False, "reason": "Verification hold"},
    )
    assert susp.status_code == 200
    assert susp.json()["is_active"] is False

    react = client.patch(
        f"/api/v1/admin/customers/{customer.id}/status",
        headers=csrf_headers(client),
        json={"is_active": True},
    )
    assert react.status_code == 200
    assert react.json()["is_active"] is True

    detail = client.get(f"/api/v1/admin/customers/{customer.id}")
    assert detail.status_code == 200
    assert len(detail.json()["notes"]) == 1

    # Homepage CMS & Public endpoint
    up = client.put(
        "/api/v1/admin/homepage/hero",
        headers=csrf_headers(client),
        json={
            "section_key": "hero",
            "eyebrow": "VAEL HERITAGE",
            "title": "Handwoven Silks in Living Light",
            "subtitle": "Pure zari loom craft.",
            "cta_label": "Explore Edit",
            "cta_url": "/shop",
            "media_url": "/videos/real-bridal-saree-shoot.mp4",
            "media_type": "video",
            "display_order": 0,
            "is_published": True,
        },
    )
    assert up.status_code == 200
    pub_home = client.get("/api/v1/homepage")
    assert pub_home.status_code == 200
    assert any(b["title"] == "Handwoven Silks in Living Light" for b in pub_home.json())

    # Settings must mask secret credentials
    cfg = client.get("/api/v1/admin/settings")
    assert cfg.status_code == 200
    assert "super_secret_rzp_key" not in cfg.text
    assert (
        client.put(
            "/api/v1/admin/settings/free_shipping_threshold",
            headers=csrf_headers(client),
            json={"value": "12000"},
        ).status_code
        == 200
    )

    # Staff creation & role update
    staff_res = client.post(
        "/api/v1/admin/staff",
        headers=csrf_headers(client),
        json={
            "full_name": "Kavya Merchandising",
            "email": "kavya.pm@example.com",
            "phone": "+919876549999",
            "password": "ProductMgr2026!",
            "roles": ["product_manager"],
        },
    )
    assert staff_res.status_code == 201
    staff_id = staff_res.json()["id"]
    role_upd = client.patch(
        f"/api/v1/admin/staff/{staff_id}/roles",
        headers=csrf_headers(client),
        json={"roles": ["order_manager"]},
    )
    assert role_upd.status_code == 200
    assert role_upd.json()["roles"] == ["order_manager"]

    # Analytics, Reports & Notifications
    assert client.get("/api/v1/admin/analytics?period=30d").status_code == 200
    assert client.get("/api/v1/admin/reports?report_type=inventory").status_code == 200
    csv_res = client.get("/api/v1/admin/reports/export?report_type=sales")
    assert csv_res.status_code == 200
    assert "Order Number" in csv_res.text

    db.add(AdminNotification(category="order", title="Test Alert", message="Order received"))
    db.commit()
    notif = client.get("/api/v1/admin/notifications")
    assert notif.status_code == 200
    assert notif.json()["unread_count"] >= 1
    assert client.post("/api/v1/admin/notifications/read-all", headers=csrf_headers(client)).status_code == 200
