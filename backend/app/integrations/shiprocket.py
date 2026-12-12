from __future__ import annotations

from decimal import Decimal
import re
from typing import Any

import httpx

from app.core.config import settings


def is_shiprocket_configured() -> bool:
    return bool(settings.SHIPROCKET_EMAIL and settings.SHIPROCKET_PASSWORD)


def check_pincode_serviceability(postal_code: str, subtotal: Decimal) -> dict[str, Any]:
    if not re.fullmatch(r"\d{6}", postal_code):
        return {"serviceable": False, "cod_available": False, "shipping_fee": None, "message": "Invalid 6-digit PIN code"}

    if is_shiprocket_configured():
        try:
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
                params={"pickup_postcode": "110003", "delivery_postcode": postal_code, "weight": 0.8, "cod": 1},
                timeout=8.0,
            )
            svc.raise_for_status()
            couriers = svc.json().get("data", {}).get("available_courier_companies", [])
            if couriers:
                best = min(couriers, key=lambda c: float(c.get("rate", 9999)))
                fee = Decimal("0.00") if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD) else Decimal(str(best.get("rate", settings.STANDARD_SHIPPING_FEE)))
                return {
                    "serviceable": True,
                    "cod_available": bool(best.get("cod")),
                    "courier_name": best.get("courier_name"),
                    "estimated_days": best.get("estimated_delivery_days"),
                    "shipping_fee": fee,
                    "source": "shiprocket",
                }
        except Exception:
            pass

    fee = Decimal("0.00") if subtotal >= Decimal(settings.FREE_SHIPPING_THRESHOLD) else Decimal(settings.STANDARD_SHIPPING_FEE)
    return {
        "serviceable": True,
        "cod_available": True,
        "courier_name": "VAEL Insured Couture Dispatch",
        "estimated_days": "4-6",
        "shipping_fee": fee,
        "source": "configured_rules",
    }
