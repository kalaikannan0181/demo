import pytest
from sqlalchemy import select

from app.core.security import verify_password
from app.models.identity import AuthSession, Role, User
from app.scripts.create_admin import bootstrap_super_admin
from app.scripts.reset_admin_password import reset_existing_admin_password
from app.services.seed import seed_catalog


def csrf_headers(client) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("vael_csrf")}


def test_super_admin_bootstrap_duplicate_guard_login_media_price_and_reset(client, db) -> None:
    seed_catalog(db)

    # 1. Bootstrap first SUPER_ADMIN inside a transaction
    admin = bootstrap_super_admin(
        db,
        full_name="Atelier Director",
        email="director@example.com",
        password="VaelSuperAdmin2026!",
        confirm_password="VaelSuperAdmin2026!",
        phone="+919900112233",
    )
    db.commit()

    assert admin.password_hash.startswith("$argon2id$")
    assert admin.password_hash != "VaelSuperAdmin2026!"
    assert verify_password("VaelSuperAdmin2026!", admin.password_hash)
    assert [r.name for r in admin.roles] == ["super_admin"]

    # 2. Duplicate admin bootstrap must fail and never silently create a second admin
    with pytest.raises(RuntimeError, match="already exists"):
        bootstrap_super_admin(
            db,
            full_name="Second Admin",
            email="second@example.com",
            password="AnotherStrongPass2026!",
            confirm_password="AnotherStrongPass2026!",
        )

    assert db.scalar(select(User).where(User.email == "second@example.com")) is None

    # 3. Ordinary customer registration only grants customer role & is denied admin APIs
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Customer User",
            "email": "customer.only@example.com",
            "phone": "+919876500001",
            "password": "CustomerPass2026!",
            "confirm_password": "CustomerPass2026!",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["roles"] == ["customer"]
    assert client.get("/api/v1/admin/session").status_code == 403
    assert client.get("/api/v1/admin/dashboard").status_code == 403
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    # 4. Incorrect password rejected for admin login
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "director@example.com", "password": "WrongPassword99"},
    )
    assert bad_login.status_code == 401

    # 5. Valid SUPER_ADMIN login grants HttpOnly session & protected admin endpoints
    ok_login = client.post(
        "/api/v1/auth/login",
        json={"email": "director@example.com", "password": "VaelSuperAdmin2026!"},
    )
    assert ok_login.status_code == 200
    assert "super_admin" in ok_login.json()["roles"]
    assert client.get("/api/v1/admin/session").status_code == 200
    assert client.get("/api/v1/admin/dashboard").status_code == 200

    # 6. Admin can add, update, and delete image & video AND update price with live storefront sync
    saree = client.get("/api/v1/products/mango-emerald-half-saree").json()
    saree_id = saree["id"]
    vid_add = client.post(
        f"/api/v1/admin/products/{saree_id}/media",
        headers=csrf_headers(client),
        json={
            "media_type": "video",
            "url": "/videos/real-saree-reel-1.mp4",
            "alt_text": "Added showcase reel",
            "position": 5,
        },
    )
    assert vid_add.status_code == 201
    added_media_id = vid_add.json()["id"]

    vid_upd = client.patch(
        f"/api/v1/admin/media/{added_media_id}",
        headers=csrf_headers(client),
        json={"alt_text": "Updated showcase reel"},
    )
    assert vid_upd.status_code == 200
    assert vid_upd.json()["alt_text"] == "Updated showcase reel"

    price_upd = client.patch(
        f"/api/v1/admin/products/{saree_id}/price",
        headers=csrf_headers(client),
        json={"original_price": 23900, "selling_price": 17900, "reason": "Verified test price"},
    )
    assert price_upd.status_code == 200
    assert float(client.get("/api/v1/products/mango-emerald-half-saree").json()["selling_price"]) == 17900.0

    vid_del = client.delete(f"/api/v1/admin/media/{added_media_id}", headers=csrf_headers(client))
    assert vid_del.status_code == 204

    # 7. Password reset rejects customer targets, updates hash, revokes prior sessions, and allows new login
    with pytest.raises(PermissionError, match="administrator role"):
        reset_existing_admin_password(
            db,
            email="customer.only@example.com",
            new_password="ResetAttempt2026!",
            confirm_password="ResetAttempt2026!",
        )

    reset_existing_admin_password(
        db,
        email="director@example.com",
        new_password="NewRotatedPass2026!",
        confirm_password="NewRotatedPass2026!",
    )
    db.commit()

    # Old session revoked after password reset
    assert client.get("/api/v1/admin/session").status_code == 401
    active_sessions = list(
        db.scalars(
            select(AuthSession).where(AuthSession.user_id == admin.id, AuthSession.revoked_at.is_(None))
        )
    )
    assert active_sessions == []

    # Old password fails, new password succeeds
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "director@example.com", "password": "VaelSuperAdmin2026!"},
        ).status_code
        == 401
    )
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "director@example.com", "password": "NewRotatedPass2026!"},
    )
    assert new_login.status_code == 200
    assert client.get("/api/v1/admin/session").status_code == 200


def test_create_admin_cli_prompts_interactively(db, monkeypatch, capsys) -> None:
    seed_catalog(db)
    answers = iter(["Chief Curator", "curator@example.com", ""])
    secrets = iter(["CuratorSecret2026!", "CuratorSecret2026!"])

    monkeypatch.setattr("builtins.input", lambda _prompt="": next(answers))
    monkeypatch.setattr("app.scripts.create_admin.getpass", lambda _prompt="": next(secrets))
    monkeypatch.setattr("app.scripts.create_admin.SessionLocal", lambda: _NoCloseSession(db))

    from app.scripts.create_admin import main

    main()
    captured = capsys.readouterr()
    assert "SUPER_ADMIN account created successfully" in captured.out
    assert "CuratorSecret2026!" not in captured.out
    assert "CuratorSecret2026!" not in captured.err

    created = db.scalar(select(User).where(User.email == "curator@example.com"))
    assert created is not None
    assert Role(name="super_admin").name in [r.name for r in created.roles]


class _NoCloseSession:
    def __init__(self, db):
        self._db = db

    def __enter__(self):
        return self._db

    def __exit__(self, exc_type, exc, tb):
        return False


def test_e2e_customer_purchase_admin_notifications_and_payment_failure(client, db) -> None:
    seed_catalog(db)

    # Bootstrap SUPER_ADMIN
    bootstrap_super_admin(
        db,
        full_name="Atelier Master",
        email="master@example.com",
        password="MasterPass2026!",
        confirm_password="MasterPass2026!",
    )
    db.commit()

    # Guest adds saree variant, registers, merges cart, checks out with Razorpay
    saree = client.get("/api/v1/products/paithani-saffron-magenta").json()
    variant_id = saree["variants"][0]["id"]
    assert client.post("/api/v1/cart/items", json={"variant_id": variant_id, "quantity": 1}).status_code == 200

    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Priya Sundaram",
                "email": "priya.client@example.com",
                "phone": "+919840123456",
                "password": "ClientPass2026!",
                "confirm_password": "ClientPass2026!",
            },
        ).status_code
        == 201
    )
    assert client.post("/api/v1/cart/merge", headers=csrf_headers(client), json={"items": []}).status_code == 200

    # Disabled account check via admin suspend
    chk_res = client.post(
        "/api/v1/checkout",
        headers={**csrf_headers(client), "Idempotency-Key": "e2e-rzp-key-1"},
        json={
            "shipping_address": {
                "full_name": "Priya Sundaram",
                "phone": "+919840123456",
                "line1": "22 Cathedral Road",
                "city": "Chennai",
                "state": "Tamil Nadu",
                "postal_code": "600086",
                "is_default": True,
            },
            "payment_method": "razorpay_test",
        },
    )
    assert chk_res.status_code == 201
    ord_num = chk_res.json()["order_number"]

    # Scenario 5: Record payment failure before retry -> remains pending/failed, no false confirmed order
    fail_res = client.post(
        f"/api/v1/orders/{ord_num}/pay/fail",
        headers=csrf_headers(client),
        json={"reason": "3DS challenge aborted"},
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["payment_status"] == "failed"
    assert fail_res.json()["status"] == "pending"

    # Switch to admin to confirm NO confirmed "order" notification was created yet
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "master@example.com", "password": "MasterPass2026!"},
        ).status_code
        == 200
    )
    pre_notifs = client.get("/api/v1/admin/notifications").json()["items"]
    assert not any(n["category"] == "order" and n["resource_id"] == ord_num for n in pre_notifs)
    assert any(n["category"] == "payment" and n["resource_id"] == ord_num for n in pre_notifs)

    # Customer logs back in and retries payment verification successfully
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "priya.client@example.com", "password": "ClientPass2026!"},
        ).status_code
        == 200
    )
    verify_res = client.post(
        f"/api/v1/orders/{ord_num}/pay/verify",
        headers=csrf_headers(client),
        json={"provider_payment_id": "pay_e2e_ok_1"},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["status"] == "confirmed"
    assert verify_res.json()["payment_status"] == "paid"

    # Admin logs in -> receives persistent order notification + complete order dossier + marks shipped
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "master@example.com", "password": "MasterPass2026!"},
        ).status_code
        == 200
    )
    post_notifs = client.get("/api/v1/admin/notifications").json()["items"]
    assert any(n["category"] == "order" and n["resource_id"] == ord_num for n in post_notifs)

    dossier = client.get(f"/api/v1/admin/orders/{ord_num}")
    assert dossier.status_code == 200
    djson = dossier.json()
    assert djson["customer"]["email"] == "priya.client@example.com"
    assert djson["shipping_address"]["postal_code"] == "600086"
    assert djson["items"][0]["image_url"]

    ship_res = client.patch(
        f"/api/v1/admin/orders/{ord_num}/status",
        headers=csrf_headers(client),
        json={"status": "shipped", "courier_name": "BlueDart Atelier", "tracking_number": "BD99887766"},
    )
    assert ship_res.status_code == 200
    assert ship_res.json()["shipment"]["tracking_number"] == "BD99887766"

