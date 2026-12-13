from __future__ import annotations

from decimal import Decimal
import re
from typing import Any

import httpx

from app.core.circuit_breaker import CircuitBreakerOpenError, circuits
from app.core.config import settings


def is_shiprocket_configured() -> bool:
    return bool(settings.SHIPROCKET_EMAIL and settings.SHIPROCKET_PASSWORD)


def check_pincode_serviceability(postal_code: str, subtotal: Decimal) -> dict[str, Any]:
    if not re.fullmatch(r"\d{6}", postal_code):
        return {
            "serviceable": False,
            "verified": False,
            "cod_available": False,
            "shipping_fee": None,
            "message": "Invalid 6-digit PIN code",
        }

    if is_shiprocket_configured():
        def _query_shiprocket() -> dict[str, Any]:
            auth_res = httpx.post(
                f"{settings.SHIPROCKET_BASE_URL}/auth/login",
                json={"email": settings.SHIPROCKET_EMAIL, "password": settings.SHIPROCKET_PASSWORD},
                timeout=8.0,
            )
            auth_res.raise_for_status()
            token = auth_res.json().get("token")
            svc = httpx.get(
                f"{settings.SHIPROCKET_BASE_URL}/courier/serviceability/",
                headers={"Authorization": f"Bearer {token}"},
                params={
                    "pickup_postcode": "110003",
                    "delivery_postcode": postal_code,
                    "weight": 0.8,
                    "cod": 1,
                },
                timeout=8.0,
            )
            svc.raise_for_status()
            couriers = svc.json().get("data", {}).get("available_courier_companies", [])
            if couriers:
                best = min(couriers, key=lambda c: float(c.get("rate", 9999)))
                fee = (
                    Decimal("0.00")
                    if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD)
                    else Decimal(str(best.get("rate", settings.STANDARD_SHIPPING_FEE)))
                )
                return {
                    "serviceable": True,
                    "verified": True,
                    "cod_available": bool(best.get("cod")),
                    "courier_name": best.get("courier_name"),
                    "estimated_days": best.get("estimated_delivery_days"),
                    "shipping_fee": fee,
                    "source": "shiprocket",
                }
            return {
                "serviceable": False,
                "verified": True,
                "cod_available": False,
                "courier_name": None,
                "shipping_fee": None,
                "source": "shiprocket",
                "message": "No courier serviceability returned for this PIN code",
            }

        try:
            return circuits.get("shiprocket").call(_query_shiprocket)
        except CircuitBreakerOpenError as exc:
            return {
                "serviceable": None,
                "verified": False,
                "cod_available": True,
                "courier_name": None,
                "shipping_fee": (
                    Decimal("0.00")
                    if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD)
                    else Decimal(settings.STANDARD_SHIPPING_FEE)
                ),
                "source": "shiprocket_circuit_open",
                "message": str(exc),
            }
        except Exception as exc:
            return {
                "serviceable": None,
                "verified": False,
                "cod_available": True,
                "courier_name": None,
                "shipping_fee": (
                    Decimal("0.00")
                    if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD)
                    else Decimal(settings.STANDARD_SHIPPING_FEE)
                ),
                "source": "shiprocket_unavailable",
                "message": f"Courier rate lookup unavailable: {exc}",
            }

    fee = (
        Decimal("0.00")
        if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD)
        else Decimal(settings.STANDARD_SHIPPING_FEE)
    )
    return {
        "serviceable": None,
        "verified": False,
        "cod_available": True,
        "courier_name": None,
        "estimated_days": None,
        "shipping_fee": fee,
        "source": "manual_unverified",
        "message": "Shiprocket not configured; standard delivery charge applied and courier will be assigned manually.",
    }
