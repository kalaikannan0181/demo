import resend

from app.core.config import settings


def send_password_reset(*, email: str, full_name: str, token: str) -> bool:
    if not settings.RESEND_API_KEY:
        return False
    resend.api_key = settings.RESEND_API_KEY
    reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
    resend.Emails.send(
        {
            "from": settings.EMAIL_FROM,
            "to": [email],
            "subject": "Reset your VAEL password",
            "html": (
                '<div style="background:#FAF8F4;color:#1E2A32;padding:40px;font-family:Arial,sans-serif">'
                "<h1 style='font-weight:400'>VAEL</h1>"
                f"<p>Hello {full_name},</p><p>Use the secure link below to reset your password. "
                "The link expires shortly and can be used once.</p>"
                f"<p><a style='background:#8C6B38;color:#fff;padding:14px 20px;text-decoration:none' "
                f"href='{reset_url}'>Reset password</a></p>"
                "<p>If you did not request this, you can ignore this message.</p></div>"
            ),
        }
    )
    return True
