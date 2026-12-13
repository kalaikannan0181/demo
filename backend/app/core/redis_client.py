from __future__ import annotations

import logging
import threading
import time
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_sync_client: Any = None
_last_retry_at: float = 0.0
_RETRY_BACKOFF_SECONDS = 5.0


def get_redis_client():
    """Return a connected synchronous Redis client or None when unconfigured/unavailable."""
    global _sync_client, _last_retry_at
    if not settings.REDIS_URL:
        return None
    if _sync_client is not None:
        return _sync_client
    now = time.monotonic()
    with _lock:
        if _sync_client is not None:
            return _sync_client
        if now - _last_retry_at < _RETRY_BACKOFF_SECONDS:
            return None
        _last_retry_at = now
        try:
            import redis

            client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
                health_check_interval=15,
            )
            client.ping()
            _sync_client = client
            return _sync_client
        except Exception as exc:
            logger.warning("Redis unavailable (%s); using in-process fallback", exc)
            _sync_client = None
            return None


def reset_redis_client() -> None:
    """Force reconnection on the next call (useful after Redis restarts or in tests)."""
    global _sync_client, _last_retry_at
    with _lock:
        if _sync_client is not None:
            try:
                _sync_client.close()
            except Exception:
                pass
        _sync_client = None
        _last_retry_at = 0.0


def check_redis_health() -> dict[str, Any]:
    if not settings.REDIS_URL:
        return {"configured": False, "status": "not_configured"}
    started = time.perf_counter()
    try:
        import redis

        client = get_redis_client()
        if client is None:
            client = redis.Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
        client.ping()
        return {
            "configured": True,
            "status": "connected",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    except Exception as exc:
        reset_redis_client()
        return {"configured": True, "status": "error", "detail": str(exc)}
