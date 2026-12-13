from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
import hashlib
import ipaddress
import logging
import threading
import time
from typing import Literal

from fastapi import Request
import jwt

from app.core.config import settings
from app.core.redis_client import get_redis_client, reset_redis_client
from app.core.security import decode_access_token

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RateLimitPolicy:
    name: str
    limit: int
    window_seconds: int
    algorithm: Literal["sliding_window", "token_bucket"] = "sliding_window"


DEFAULT_POLICIES: dict[str, RateLimitPolicy] = {
    "auth_login": RateLimitPolicy("auth_login", limit=10, window_seconds=60, algorithm="sliding_window"),
    "auth_register": RateLimitPolicy("auth_register", limit=6, window_seconds=300, algorithm="sliding_window"),
    "auth_recovery": RateLimitPolicy("auth_recovery", limit=5, window_seconds=300, algorithm="sliding_window"),
    "catalog_read": RateLimitPolicy("catalog_read", limit=180, window_seconds=60, algorithm="token_bucket"),
    "coupon_validate": RateLimitPolicy("coupon_validate", limit=30, window_seconds=60, algorithm="sliding_window"),
    "cart_write": RateLimitPolicy("cart_write", limit=60, window_seconds=60, algorithm="token_bucket"),
    "payments_write": RateLimitPolicy("payments_write", limit=20, window_seconds=60, algorithm="sliding_window"),
    "admin_write": RateLimitPolicy("admin_write", limit=90, window_seconds=60, algorithm="token_bucket"),
}


@dataclass
class RateLimitResult:
    allowed: bool
    policy_name: str
    limit: int
    remaining: int
    retry_after: int
    backend: str


def _parse_trusted_networks() -> list[ipaddress._BaseNetwork]:
    nets: list[ipaddress._BaseNetwork] = []
    for raw in settings.TRUSTED_PROXIES.split(","):
        token = raw.strip()
        if not token:
            continue
        try:
            nets.append(ipaddress.ip_network(token, strict=False))
        except ValueError:
            continue
    return nets


def _is_trusted_proxy(host: str | None) -> bool:
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(ip in net for net in _parse_trusted_networks())


def extract_client_ip(request: Request) -> str:
    """Resolve client IP without blindly trusting X-Forwarded-For from untrusted callers."""
    peer_host = request.client.host if request.client else "127.0.0.1"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and _is_trusted_proxy(peer_host):
        hops = [part.strip() for part in forwarded.split(",") if part.strip()]
        # Walk backwards skipping trusted proxy hops so client-injected leftmost IPs cannot spoof identity.
        for hop in reversed(hops):
            if not _is_trusted_proxy(hop):
                return hop
        if hops:
            return hops[0]
    real_ip = request.headers.get("x-real-ip")
    if real_ip and _is_trusted_proxy(peer_host):
        return real_ip.strip()
    return peer_host


def resolve_rate_subject(request: Request) -> str:
    """Prefer authenticated user identity over IP when a valid VAEL session cookie is present."""
    token = request.cookies.get("vael_access")
    if token:
        try:
            payload = decode_access_token(token)
            if payload.get("sub"):
                return f"user:{payload['sub']}"
        except (jwt.InvalidTokenError, KeyError, ValueError):
            pass
    return f"ip:{extract_client_ip(request)}"


def classify_request_policy(method: str, path: str) -> RateLimitPolicy | None:
    if path.startswith("/api/v1/payments/razorpay/webhook") or path.startswith("/api/v1/health"):
        return None
    if path == "/api/v1/auth/login" and method == "POST":
        return DEFAULT_POLICIES["auth_login"]
    if path == "/api/v1/auth/register" and method == "POST":
        return DEFAULT_POLICIES["auth_register"]
    if path in {
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
    } and method == "POST":
        return DEFAULT_POLICIES["auth_recovery"]
    if path.startswith("/api/v1/admin") and method in {"POST", "PUT", "PATCH", "DELETE"}:
        return DEFAULT_POLICIES["admin_write"]
    if (
        path.startswith("/api/v1/payments")
        or path.startswith("/api/v1/checkout")
        or path.endswith("/pay/verify")
        or path.endswith("/pay/fail")
        or path.endswith("/refund-request")
    ) and method == "POST":
        return DEFAULT_POLICIES["payments_write"]
    if path in {"/api/v1/coupons/validate", "/api/v1/orders/coupons/validate"} and method == "POST":
        return DEFAULT_POLICIES["coupon_validate"]
    if path.startswith("/api/v1/cart"):
        return DEFAULT_POLICIES["cart_write"]
    if path.startswith("/api/v1/products") or path.startswith("/api/v1/categories") or path.startswith("/api/v1/collections"):
        return DEFAULT_POLICIES["catalog_read"]
    return None


class DistributedRateLimiter:
    """Redis-backed rate limiter supporting Sliding Window & Token Bucket with safe in-process fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._overrides: dict[str, RateLimitPolicy] = {}
        self._sliding_local: dict[str, deque[float]] = defaultdict(deque)
        self._bucket_local: dict[str, tuple[float, float]] = {}

    def get_policy(self, policy: RateLimitPolicy) -> RateLimitPolicy:
        return self._overrides.get(policy.name, policy)

    def set_policy_override(self, policy: RateLimitPolicy) -> None:
        with self._lock:
            self._overrides[policy.name] = policy

    def clear_overrides(self) -> None:
        with self._lock:
            self._overrides.clear()

    def reset_local(self) -> None:
        with self._lock:
            self._sliding_local.clear()
            self._bucket_local.clear()

    def check(self, policy: RateLimitPolicy, subject_key: str) -> RateLimitResult:
        active = self.get_policy(policy)
        redis_client = get_redis_client()
        redis_key = f"vael:rl:{active.name}:{hashlib.sha256(subject_key.encode('utf-8')).hexdigest()[:24]}"

        if redis_client is not None:
            try:
                if active.algorithm == "sliding_window":
                    now = time.time()
                    window_start = now - active.window_seconds
                    member = f"{now}:{time.monotonic_ns()}"
                    pipe = redis_client.pipeline()
                    pipe.zremrangebyscore(redis_key, 0, window_start)
                    pipe.zadd(redis_key, {member: now})
                    pipe.zcard(redis_key)
                    pipe.expire(redis_key, active.window_seconds + 2)
                    _, _, count, _ = pipe.execute()
                    if int(count) > active.limit:
                        redis_client.zrem(redis_key, member)
                        return RateLimitResult(
                            allowed=False,
                            policy_name=active.name,
                            limit=active.limit,
                            remaining=0,
                            retry_after=max(1, active.window_seconds),
                            backend="redis",
                        )
                    return RateLimitResult(
                        allowed=True,
                        policy_name=active.name,
                        limit=active.limit,
                        remaining=max(0, active.limit - int(count)),
                        retry_after=0,
                        backend="redis",
                    )
                else:
                    # Redis Token Bucket via Hash (tokens, last_ts)
                    now = time.time()
                    rate = active.limit / active.window_seconds
                    raw = redis_client.hmget(redis_key, "tokens", "ts")
                    tokens = float(raw[0]) if raw[0] is not None else float(active.limit)
                    last_ts = float(raw[1]) if raw[1] is not None else now
                    tokens = min(float(active.limit), tokens + max(0.0, now - last_ts) * rate)
                    if tokens < 1.0:
                        retry_after = max(1, int((1.0 - tokens) / rate) + 1)
                        return RateLimitResult(
                            allowed=False,
                            policy_name=active.name,
                            limit=active.limit,
                            remaining=0,
                            retry_after=retry_after,
                            backend="redis",
                        )
                    tokens -= 1.0
                    pipe = redis_client.pipeline()
                    pipe.hset(redis_key, mapping={"tokens": f"{tokens:.4f}", "ts": f"{now:.4f}"})
                    pipe.expire(redis_key, active.window_seconds * 2)
                    pipe.execute()
                    return RateLimitResult(
                        allowed=True,
                        policy_name=active.name,
                        limit=active.limit,
                        remaining=int(tokens),
                        retry_after=0,
                        backend="redis",
                    )
            except Exception as exc:
                logger.warning("Redis rate limiter error (%s); falling back to memory", exc)
                reset_redis_client()

        now = time.monotonic()
        with self._lock:
            if active.algorithm == "sliding_window":
                events = self._sliding_local[redis_key]
                cutoff = now - active.window_seconds
                while events and events[0] <= cutoff:
                    events.popleft()
                if len(events) >= active.limit:
                    retry_after = max(1, int(events[0] + active.window_seconds - now) + 1)
                    return RateLimitResult(
                        allowed=False,
                        policy_name=active.name,
                        limit=active.limit,
                        remaining=0,
                        retry_after=retry_after,
                        backend="memory",
                    )
                events.append(now)
                return RateLimitResult(
                    allowed=True,
                    policy_name=active.name,
                    limit=active.limit,
                    remaining=max(0, active.limit - len(events)),
                    retry_after=0,
                    backend="memory",
                )

            rate = active.limit / active.window_seconds
            tokens, last_ts = self._bucket_local.get(redis_key, (float(active.limit), now))
            tokens = min(float(active.limit), tokens + max(0.0, now - last_ts) * rate)
            if tokens < 1.0:
                self._bucket_local[redis_key] = (tokens, now)
                retry_after = max(1, int((1.0 - tokens) / rate) + 1)
                return RateLimitResult(
                    allowed=False,
                    policy_name=active.name,
                    limit=active.limit,
                    remaining=0,
                    retry_after=retry_after,
                    backend="memory",
                )
            tokens -= 1.0
            self._bucket_local[redis_key] = (tokens, now)
            return RateLimitResult(
                allowed=True,
                policy_name=active.name,
                limit=active.limit,
                remaining=int(tokens),
                retry_after=0,
                backend="memory",
            )


rate_limiter = DistributedRateLimiter()
