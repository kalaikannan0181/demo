from __future__ import annotations

import json
import time
from typing import Any


class CatalogCache:
    """In-process TTL cache (with optional Redis hook) for public catalog queries."""

    def __init__(self, ttl_seconds: int = 30) -> None:
        self.ttl = ttl_seconds
        self._store: dict[str, tuple[float, str]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if time.time() > expires_at:
            self._store.pop(key, None)
            return None
        return json.loads(raw)

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (time.time() + self.ttl, json.dumps(value, default=str))

    def invalidate_catalog(self) -> None:
        self._store.clear()


catalog_cache = CatalogCache()
