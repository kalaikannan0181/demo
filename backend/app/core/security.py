import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    return password_hash.verify(password, encoded)


def new_secret() -> str:
    return secrets.token_urlsafe(48)


def digest_secret(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def is_expired(value: datetime) -> bool:
    comparable = value if value.tzinfo else value.replace(tzinfo=UTC)
    return comparable <= datetime.now(UTC)


def create_access_token(*, user_id: UUID, session_id: UUID, roles: list[str]) -> str:
    if not settings.SECRET_KEY:
        raise RuntimeError("SECRET_KEY must be configured before issuing tokens")
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(session_id),
            "roles": roles,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    if not settings.SECRET_KEY:
        raise jwt.InvalidTokenError("Token signing is not configured")
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload
