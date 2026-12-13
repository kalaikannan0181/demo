from __future__ import annotations

import logging

import httpx

from app.core.circuit_breaker import CircuitBreakerOpenError, circuits
from app.core.config import settings

logger = logging.getLogger(__name__)


def send_transactional_email(*, to: str, subject: str, html: str) -> bool:
    if not settings.RESEND_API_KEY:
        logger.info("Resend not configured; skipped email '%s' to %s", subject, to)
        return False

    def _send() -> bool:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
            json={"from": settings.EMAIL_FROM, "to": [to], "subject": subject, "html": html},
            timeout=10.0,
        )
        response.raise_for_status()
        return True

    try:
        return circuits.get("resend").call(_send)
    except CircuitBreakerOpenError as exc:
        logger.warning("Resend circuit OPEN; skipped email '%s' to %s: %s", subject, to, exc)
        return False
    except Exception as exc:
        logger.warning("Email delivery failed for %s: %s", to, exc)
        return False


def _email_shell(title: str, body_html: str) -> str:
    return (
        "<div style='font-family:Georgia,serif;color:#1e2a32;padding:28px;background:#faf8f4;border:1px solid #d8d2c4'>"
        "<p style='letter-spacing:0.2em;font-size:11px;color:#8c6b38;margin:0 0 12px'>VAEL SAREE ATELIER</p>"
        f"<h2 style='margin:0 0 14px;font-weight:400'>{title}</h2>"
        f"{body_html}"
        "</div>"
    )


def order_confirmation_html(*, full_name: str, order_number: str, grand_total: str) -> str:
    return _email_shell(
        f"Thank you, {full_name}.",
        f"<p>Your saree order <strong>{order_number}</strong> for <strong>₹{grand_total}</strong> "
        "has been confirmed and is being prepared with care.</p>",
    )


def payment_failed_html(*, full_name: str, order_number: str, reason: str) -> str:
    return _email_shell(
        f"Payment attention needed for {order_number}",
        f"<p>Dear {full_name}, payment for order <strong>{order_number}</strong> was not completed "
        f"({reason}). You can safely retry payment from your VAEL Client Account.</p>",
    )


def shipment_update_html(
    *, full_name: str, order_number: str, status: str, courier: str | None = None, tracking_number: str | None = None
) -> str:
    tracking_line = (
        f"<p>Courier: <strong>{courier}</strong> · Tracking: <strong>{tracking_number}</strong></p>"
        if courier and tracking_number
        else ""
    )
    return _email_shell(
        f"Order {order_number} · {status.replace('_', ' ').title()}",
        f"<p>Dear {full_name}, your saree order <strong>{order_number}</strong> is now "
        f"<strong>{status.replace('_', ' ')}</strong>.</p>{tracking_line}",
    )


def refund_update_html(*, full_name: str, order_number: str, amount: str, status: str) -> str:
    return _email_shell(
        f"Refund {status.title()} · {order_number}",
        f"<p>Dear {full_name}, your refund of <strong>₹{amount}</strong> for order "
        f"<strong>{order_number}</strong> is now <strong>{status}</strong>.</p>",
    )
