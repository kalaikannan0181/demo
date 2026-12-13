from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

import httpx

from app.core.circuit_breaker import circuits
from app.core.config import settings


def is_razorpay_configured() -> bool:
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def create_razorpay_order(amount_paise: int, receipt: str) -> dict[str, Any]:
    if not is_razorpay_configured():
        if settings.APP_ENV == "production":
            raise RuntimeError("Razorpay credentials must be configured in production.")
        return {
            "id": f"order_test_{secrets.token_hex(6)}",
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
            "mode": "test_simulation",
        }
    def _do_create() -> dict[str, Any]:
        response = httpx.post(
            "https://api.razorpay.com/v1/orders",
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            json={"amount": amount_paise, "currency": "INR", "receipt": receipt, "payment_capture": 1},
            timeout=10.0,
        )
        response.raise_for_status()
        data = response.json()
        data["mode"] = "live_api"
        return data

    return circuits.get("razorpay").call(_do_create)


def fetch_razorpay_payment(payment_id: str) -> dict[str, Any]:
    if not is_razorpay_configured():
        raise RuntimeError("Razorpay credentials are not configured.")

    def _do_fetch() -> dict[str, Any]:
        response = httpx.get(
            f"https://api.razorpay.com/v1/payments/{payment_id}",
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            timeout=10.0,
        )
        response.raise_for_status()
        return response.json()

    return circuits.get("razorpay").call(_do_fetch)


def verify_checkout_signature(order_id: str, payment_id: str, signature: str) -> bool:
    if not settings.RAZORPAY_KEY_SECRET:
        return False
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        return False
    expected = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def create_razorpay_refund(payment_id: str, amount_paise: int, reason: str) -> dict[str, Any]:
    if not is_razorpay_configured():
        if settings.APP_ENV == "production":
            raise RuntimeError("Razorpay credentials must be configured to process refunds in production.")
        return {
            "id": f"rfnd_test_{secrets.token_hex(6)}",
            "status": "processed",
            "mode": "test_simulation",
        }
    def _do_refund() -> dict[str, Any]:
        response = httpx.post(
            f"https://api.razorpay.com/v1/payments/{payment_id}/refund",
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            json={"amount": amount_paise, "notes": {"reason": reason[:200]}},
            timeout=10.0,
        )
        response.raise_for_status()
        return response.json()

    return circuits.get("razorpay").call(_do_refund)
