from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models.identity import AuthSession, PasswordResetToken, Role, User

ACCOUNT = {
    "full_name": "Aarav Mehta",
    "email": "aarav@example.com",
    "phone": "+919876543210",
    "password": "Considered2026",
    "confirm_password": "Considered2026",
}


def csrf(client) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("vael_csrf")}


def register(client):
    return client.post("/api/v1/auth/register", json=ACCOUNT)


def test_registration_duplicate_login_and_logout(client) -> None:
    response = register(client)
    assert response.status_code == 201
    assert response.json()["email"] == ACCOUNT["email"]
    assert "customer" in response.json()["roles"]
    assert client.cookies.get("vael_access")
    assert client.cookies.get("vael_refresh")
    assert register(client).status_code == 409

    assert client.get("/api/v1/auth/me").status_code == 200
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": ACCOUNT["email"], "password": "wrong-password"},
        ).status_code
        == 401
    )
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert client.post("/api/v1/auth/logout", headers=csrf(client)).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_refresh_rotation_rejects_reuse(client) -> None:
    register(client)
    old_refresh = client.cookies.get("vael_refresh")
    old_csrf = client.cookies.get("vael_csrf")
    response = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf})
    assert response.status_code == 200
    assert client.cookies.get("vael_refresh") != old_refresh

    client.cookies.set("vael_refresh", old_refresh, path="/api/v1/auth")
    client.cookies.set("vael_csrf", old_csrf, path="/")
    assert (
        client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": old_csrf}).status_code
        == 401
    )


def test_csrf_and_customer_admin_restrictions(client) -> None:
    register(client)
    assert (
        client.patch(
            "/api/v1/auth/me",
            json={"full_name": "Aarav M.", "phone": "+919876543210"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/admin/session").status_code == 403
    assert (
        client.patch(
            "/api/v1/auth/me",
            headers=csrf(client),
            json={"full_name": "Aarav M.", "phone": "+919876543210"},
        ).status_code
        == 200
    )


def test_expired_session_is_rejected(client, db) -> None:
    register(client)
    session = db.scalar(select(AuthSession))
    session.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_password_reset_is_one_time_and_revokes_sessions(client, monkeypatch) -> None:
    register(client)
    captured = {}

    def capture(**kwargs):
        captured.update(kwargs)
        return True

    monkeypatch.setattr("app.services.auth.send_password_reset", capture)
    response = client.post(
        "/api/v1/auth/forgot-password", json={"email": ACCOUNT["email"]}
    )
    assert response.status_code == 200
    token = captured["token"]
    reset = {
        "token": token,
        "password": "NewConsidered2026",
        "confirm_password": "NewConsidered2026",
    }
    assert client.post("/api/v1/auth/reset-password", json=reset).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json=reset).status_code == 400
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": ACCOUNT["email"], "password": "NewConsidered2026"},
        ).status_code
        == 200
    )


def test_admin_role_grants_admin_endpoint(client, db) -> None:
    register(client)
    user = db.scalar(select(User).where(User.email == ACCOUNT["email"]))
    role = Role(name="admin")
    user.roles.append(role)
    db.commit()
    client.post("/api/v1/auth/refresh", headers=csrf(client))
    assert client.get("/api/v1/admin/session").status_code == 200
