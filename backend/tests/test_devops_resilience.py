from __future__ import annotations

import hashlib
import hmac
import json
import time
from types import SimpleNamespace

from sqlalchemy import select
from starlette.requests import Request

from app.core.cache import catalog_cache
from app.core.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, circuits
from app.core.config import settings
from app.core.metrics import metrics
from app.core.rate_limit import DEFAULT_POLICIES, RateLimitPolicy, extract_client_ip, rate_limiter
from app.integrations.shiprocket import check_pincode_serviceability
from app.models.identity import Role, User
from app.services.seed import seed_catalog


class FakeRedis:
    """In-memory deterministic Redis double covering cache, sorted-set, hash, and version keys."""

    def __init__(self) -> None:
        self.kv: dict[str, str] = {}
        self.zsets: dict[str, dict[str, float]] = {}
        self.hashes: dict[str, dict[str, str]] = {}

    def ping(self) -> bool:
        return True

    def get(self, key: str):
        return self.kv.get(key)

    def setnx(self, key: str, value: str) -> bool:
        if key not in self.kv:
            self.kv[key] = value
            return True
        return False

    def setex(self, key: str, _ttl: int, value: str) -> bool:
        self.kv[key] = value
        return True

    def incr(self, key: str) -> int:
        nxt = int(self.kv.get(key, "0")) + 1
        self.kv[key] = str(nxt)
        return nxt

    def zrem(self, key: str, member: str) -> None:
        if key in self.zsets:
            self.zsets[key].pop(member, None)

    def hmget(self, key: str, *fields: str) -> list[str | None]:
        h = self.hashes.get(key, {})
        return [h.get(f) for f in fields]

    def pipeline(self):
        return _FakePipeline(self)


class _FakePipeline:
    def __init__(self, r: FakeRedis) -> None:
        self.r = r
        self.ops: list = []

    def zremrangebyscore(self, key: str, _min_s: float, max_s: float):
        def _op():
            z = self.r.zsets.setdefault(key, {})
            for m in [k for k, v in z.items() if v <= max_s]:
                del z[m]
            return 0
        self.ops.append(_op)
        return self

    def zadd(self, key: str, mapping: dict[str, float]):
        def _op():
            self.r.zsets.setdefault(key, {}).update(mapping)
            return len(mapping)
        self.ops.append(_op)
        return self

    def zcard(self, key: str):
        self.ops.append(lambda: len(self.r.zsets.get(key, {})))
        return self

    def hset(self, key: str, mapping: dict[str, str]):
        def _op():
            self.r.hashes.setdefault(key, {}).update(mapping)
            return len(mapping)
        self.ops.append(_op)
        return self

    def expire(self, _key: str, _ttl: int):
        self.ops.append(lambda: True)
        return self

    def execute(self):
        return [op() for op in self.ops]


def _csrf(client) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("vael_csrf")}


def test_rate_limiting_policies_shared_ip_isolation_and_spoof_protection(client, db, monkeypatch) -> None:
    seed_catalog(db)
    rate_limiter.reset_local()
    fake_redis = FakeRedis()
    monkeypatch.setattr("app.core.rate_limit.get_redis_client", lambda: fake_redis)
    rate_limiter.set_policy_override(
        RateLimitPolicy("auth_login", limit=3, window_seconds=60, algorithm="sliding_window")
    )

    # Trusted proxy vs untrusted forwarded IP spoofing check
    untrusted_req = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/products",
            "client": ("198.51.100.25", 12345),
            "headers": [(b"x-forwarded-for", b"203.0.113.99")],
        }
    )
    assert extract_client_ip(untrusted_req) == "198.51.100.25"

    trusted_req = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/products",
            "client": ("127.0.0.1", 12345),
            "headers": [(b"x-forwarded-for", b"203.0.113.7, 172.16.0.5")],
        }
    )
    assert extract_client_ip(trusted_req) == "203.0.113.7"

    # Register Alice & Bob
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alice Test",
            "email": "alice.rl@example.com",
            "phone": "+919840010001",
            "password": "AlicePassword2026!",
            "confirm_password": "AlicePassword2026!",
        },
    )
    client.post("/api/v1/auth/logout", headers=_csrf(client))
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Bob Test",
            "email": "bob.rl@example.com",
            "phone": "+919840010002",
            "password": "BobPassword2026!",
            "confirm_password": "BobPassword2026!",
        },
    )
    client.post("/api/v1/auth/logout", headers=_csrf(client))

    # Exceed login limit for Alice -> 4th attempt returns 429 with Retry-After
    for _ in range(3):
        r = client.post("/api/v1/auth/login", json={"email": "alice.rl@example.com", "password": "wrong"})
        assert r.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"email": "alice.rl@example.com", "password": "wrong"})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1

    # Bob on the SAME IP is NOT locked out by Alice's brute-force attempts
    bob_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob.rl@example.com", "password": "BobPassword2026!"},
    )
    assert bob_login.status_code == 200

    # Webhooks remain exempt from shopper rate limiting
    monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", "wh_rl_secret")
    for idx in range(5):
        payload = json.dumps({"event": "payment.captured", "idx": idx}).encode()
        sig = hmac.new(b"wh_rl_secret", payload, hashlib.sha256).hexdigest()
        wh = client.post(
            "/api/v1/payments/razorpay/webhook",
            content=payload,
            headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": f"evt_rl_{idx}"},
        )
        assert wh.status_code == 200


def test_redis_catalog_cache_hit_miss_db_count_and_price_invalidation(client, db, monkeypatch) -> None:
    seed_catalog(db)
    fake_redis = FakeRedis()
    monkeypatch.setattr("app.core.cache.get_redis_client", lambda: fake_redis)
    catalog_cache.invalidate_catalog()

    # Cold fetch -> cache miss executes DB queries
    before_q = metrics.snapshot()["db_queries_total"]
    r1 = client.get("/api/v1/products/paithani-saffron-magenta")
    assert r1.status_code == 200
    after_miss_q = metrics.snapshot()["db_queries_total"]
    assert after_miss_q > before_q

    # Warm fetch -> cache hit serves from Redis with ZERO DB queries
    hits_before = metrics.snapshot()["cache"]["hits"]
    r2 = client.get("/api/v1/products/paithani-saffron-magenta")
    assert r2.status_code == 200
    after_hit_q = metrics.snapshot()["db_queries_total"]
    hits_after = metrics.snapshot()["cache"]["hits"]
    assert hits_after == hits_before + 1
    assert after_hit_q == after_miss_q

    # Register & elevate to admin, then update product price -> cache invalidates immediately
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Admin Cache",
            "email": "admin.cache@example.com",
            "phone": "+919840010003",
            "password": "AdminCache2026!",
            "confirm_password": "AdminCache2026!",
        },
    )
    user = db.scalar(select(User).where(User.email == "admin.cache@example.com"))
    role = db.scalar(select(Role).where(Role.name == "admin"))
    assert user and role
    user.roles.append(role)
    db.commit()

    prod_id = r1.json()["id"]
    upd = client.put(
        f"/api/v1/admin/products/{prod_id}",
        headers=_csrf(client),
        json={"selling_price": 29999, "original_price": 34999},
    )
    assert upd.status_code == 200

    # Next customer GET immediately sees updated price 29999
    r3 = client.get("/api/v1/products/paithani-saffron-magenta")
    assert r3.status_code == 200
    assert float(r3.json()["selling_price"]) == 29999.0


def test_circuit_breaker_lifecycle_and_dependency_isolation(monkeypatch) -> None:
    cb = CircuitBreaker("shiprocket_unit", failure_threshold=2, recovery_seconds=1, half_open_max_calls=1)

    def flaky(fail: bool) -> str:
        if fail:
            raise ConnectionError("upstream timeout")
        return "recovered"

    # Closed -> 2 failures -> OPEN
    for _ in range(2):
        try:
            cb.call(flaky, True)
        except ConnectionError:
            pass
    assert cb.state == "open"

    # Rejects immediately while OPEN without calling upstream
    called = False

    def spy() -> str:
        nonlocal called
        called = True
        return "ok"

    try:
        cb.call(spy)
        assert False, "Expected CircuitBreakerOpenError"
    except CircuitBreakerOpenError:
        assert not called

    # Wait recovery_seconds -> HALF_OPEN -> success -> CLOSED
    time.sleep(1.05)
    assert cb.state == "half_open"
    assert cb.call(flaky, False) == "recovered"
    assert cb.state == "closed"

    # Integration check: Shiprocket HTTP outage trips circuit & returns degraded fallback cleanly
    circuits.reset_all()
    monkeypatch.setattr(settings, "SHIPROCKET_EMAIL", "ops@vael.example")
    monkeypatch.setattr(settings, "SHIPROCKET_PASSWORD", "secret")
    monkeypatch.setattr(settings, "CIRCUIT_FAILURE_THRESHOLD", 2)
    circuits.get("shiprocket").failure_threshold = 2

    def broken_post(*_args, **_kwargs):
        raise ConnectionError("Shiprocket unreachable")

    monkeypatch.setattr("app.integrations.shiprocket.httpx.post", broken_post)
    from decimal import Decimal

    res1 = check_pincode_serviceability("600086", Decimal("5000"))
    res2 = check_pincode_serviceability("600086", Decimal("5000"))
    res3 = check_pincode_serviceability("600086", Decimal("5000"))
    assert res1["verified"] is False
    assert res2["verified"] is False
    assert res3["source"] == "shiprocket_circuit_open"


def test_gateway_headers_payload_limit_probes_and_protected_metrics(client, db) -> None:
    seed_catalog(db)

    # Health liveness & readiness probes + gateway headers
    live = client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "alive"
    assert "X-Request-ID" in live.headers
    assert "X-Backend-Instance" in live.headers

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["database"] == "connected"

    # Gateway payload size protection (413)
    huge = client.post(
        "/api/v1/coupons/validate",
        headers={"Content-Length": str(settings.MAX_REQUEST_BODY_BYTES + 1024), "Content-Type": "application/json"},
        content=b"{}",
    )
    assert huge.status_code == 413

    # Metrics endpoints require admin authentication
    assert client.get("/api/v1/admin/metrics").status_code == 401
    assert client.get("/api/v1/admin/metrics/prometheus").status_code == 401

    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Admin Ops",
            "email": "admin.ops.metrics@example.com",
            "phone": "+919840010004",
            "password": "AdminMetrics2026!",
            "confirm_password": "AdminMetrics2026!",
        },
    )
    user = db.scalar(select(User).where(User.email == "admin.ops.metrics@example.com"))
    role = db.scalar(select(Role).where(Role.name == "admin"))
    assert user and role
    user.roles.append(role)
    db.commit()

    m_json = client.get("/api/v1/admin/metrics")
    assert m_json.status_code == 200
    body = m_json.json()
    assert "p95_latency_ms" in body["metrics"]
    assert body["dependencies"]["postgres"] == "connected"
    assert "razorpay" in body["circuits"]

    m_prom = client.get("/api/v1/admin/metrics/prometheus")
    assert m_prom.status_code == 200
    assert "vael_http_requests_total" in m_prom.text
    assert "vael_circuit_breaker_state" in m_prom.text


def test_supabase_connection_normalization_ssl_pooler_and_idempotent_seed(db) -> None:
    from app.core.config import Settings

    supa = Settings(
        APP_ENV="production",
        DATABASE_URL="postgres://vael_app_runtime:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
        MIGRATION_DATABASE_URL="postgresql://postgres:owner@db.projref.supabase.co:5432/postgres",
        SECRET_KEY="x" * 32,
    )
    assert supa.DATABASE_URL.startswith("postgresql+psycopg://")
    assert supa.effective_migration_database_url.startswith("postgresql+psycopg://")
    assert supa.database_connect_args == {"sslmode": "require", "prepare_threshold": None}

    # Seed twice and verify admin price edit is preserved on repeat seed
    seed_catalog(db)
    prod = db.scalar(select(User))  # verify session queries cleanly
    from app.models.catalog import Product

    kanjee = db.scalar(select(Product).where(Product.slug == "kanjeevaram-crimson-bridal"))
    assert kanjee is not None
    kanjee.original_price = 48000
    kanjee.selling_price = 42500
    db.commit()

    seed_catalog(db)
    db.refresh(kanjee)
    assert float(kanjee.selling_price) == 42500.0

