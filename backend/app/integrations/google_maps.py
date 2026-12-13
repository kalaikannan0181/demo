from __future__ import annotations

from typing import Any

import httpx

from app.core.circuit_breaker import CircuitBreakerOpenError, circuits
from app.core.config import settings


def autocomplete_address(query: str) -> dict[str, Any]:
    if not settings.GOOGLE_MAPS_API_KEY:
        return {"configured": False, "suggestions": []}

    def _query_maps() -> dict[str, Any]:
        res = httpx.get(
            "https://maps.googleapis.com/maps/api/place/autocomplete/json",
            params={"input": query, "components": "country:in", "key": settings.GOOGLE_MAPS_API_KEY},
            timeout=6.0,
        )
        res.raise_for_status()
        predictions = res.json().get("predictions", [])
        return {
            "configured": True,
            "suggestions": [
                {"place_id": item.get("place_id"), "description": item.get("description")}
                for item in predictions[:6]
            ],
        }

    try:
        return circuits.get("google_maps").call(_query_maps)
    except (CircuitBreakerOpenError, Exception):
        return {"configured": True, "suggestions": [], "degraded": True}
