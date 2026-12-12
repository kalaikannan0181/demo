from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_transactional_email(*, to: str, subject: str, html: str) -> bool:
    if not settings.RESEND_API_KEY:
        logger.info("Resend not configured; skipped email '%s' to %s", subject, to)
        return False
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
            json={"from": settings.EMAIL_FROM, "to": [to], "subject": subject, "html": html},
            timeout=10.0,
        )
        response.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("Email delivery failed for %s: %s", to, exc)
        return False


def order_confirmation_html(*, full_name: str, order_number: str, grand_total: str) -> str:
    return (
        "<div style='font-family:Georgia,serif;color:#1e2a32;padding:24px;background:#faf8f4'>"
        f"<p style='letter-spacing:0.2em;font-size:11px'>VAEL SAREE ATELIER</p>"
        f"<h2>Thank you, {full_name}.</h2>"
        f"<p>Your saree order <strong>{order_number}</strong> for <strong>₹{grand_total}</strong> "
        "has been received and is being prepared with care.</p>"
        "</div>"
    )
