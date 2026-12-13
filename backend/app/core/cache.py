from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any

from app.core.config import settings
from app.core.metrics import metrics
from app.core.redis_client import get_redis_client, reset_redis_client

logger = logging.getLogger(__name__)

_VERSION_REDIS_KEY = "vael:catalog:version"


class CatalogCache:
    """Redis-first cache-aside layer for public catalog queries with safe local fallback."""

    def __init__(self, ttl_seconds: int = 120) -> None:
        self.ttl = ttl_seconds
        self._lock = threading.Lock()
        self._local_version = 1
        self._store: dict[str, tuple[float, str]] = {}

    def _current_version(self, redis_client: Any) -> int:
        if redis_client is None:
            return self._local_version
        try:
            ver = redis_client.get(_VERSION_REDIS_KEY)
            if ver is None:
                redis_client.setnx(_VERSION_REDIS_KEY, "1")
                return 1
            return int(ver)
        except Exception as exc:
            logger.warning("Redis cache version lookup error: %s", exc)
            reset_redis_client()
            metrics.record_cache(hit=None, duration_ms=0.0, error=True)
            return self._local_version

    def _scoped_key(self, key: str, redis_client: Any) -> str:
        clean = key if key.startswith("vael:") else f"vael:{key}"
        ver = self._current_version(redis_client)
        return f"{clean}:v{ver}"

    def get(self, key: str) -> Any | None:
        started = time.perf_counter()
        redis_client = get_redis_client()
        scoped_key = self._scoped_key(key, redis_client)
        if redis_client is not None:
            try:
                raw = redis_client.get(scoped_key)
                elapsed_ms = (time.perf_counter() - started) * 1000
                if raw is not None:
                    metrics.record_cache(hit=True, duration_ms=elapsed_ms)
                    return json.loads(raw)
                metrics.record_cache(hit=False, duration_ms=elapsed_ms)
                return None
            except Exception as exc:
                logger.warning("Redis cache GET failed for %s: %s", key, exc)
                reset_redis_client()
                metrics.record_cache(hit=None, duration_ms=(time.perf_counter() - started) * 1000, error=True)

        with self._lock:
            entry = self._store.get(scoped_key)
            elapsed_ms = (time.perf_counter() - started) * 1000
            if not entry:
                metrics.record_cache(hit=False, duration_ms=elapsed_ms)
                return None
            expires_at, raw = entry
            if time.time() > expires_at:
                self._store.pop(scoped_key, None)
                metrics.record_cache(hit=False, duration_ms=elapsed_ms)
                return None
            metrics.record_cache(hit=True, duration_ms=elapsed_ms)
            return json.loads(raw)

    def set(self, key: str, value: Any, *, ttl_seconds: int | None = None) -> None:
        ttl = ttl_seconds if ttl_seconds is not None else settings.CACHE_PRODUCT_TTL_SECONDS or self.ttl
        serialized = json.dumps(value, default=str)
        redis_client = get_redis_client()
        scoped_key = self._scoped_key(key, redis_client)
        if redis_client is not None:
            try:
                redis_client.setex(scoped_key, ttl, serialized)
                return
            except Exception as exc:
                logger.warning("Redis cache SET failed for %s: %s", key, exc)
                reset_redis_client()
                metrics.record_cache(hit=None, duration_ms=0.0, error=True)

        with self._lock:
            self._store[scoped_key] = (time.time() + ttl, serialized)

    def invalidate_catalog(self) -> int:
        """Atomically bump catalog cache version across all backend instances and clear local cache."""
        with self._lock:
            self._local_version += 1
            self._store.clear()
        redis_client = get_redis_client()
        if redis_client is not None:
            try:
                return int(redis_client.incr(_VERSION_REDIS_KEY))
            except Exception as exc:
                logger.warning("Redis cache invalidation error: %s", exc)
                reset_redis_client()
                metrics.record_cache(hit=None, duration_ms=0.0, error=True)
        return self._local_version


catalog_cache = CatalogCache()
