from dataclasses import dataclass
from typing import Annotated, Callable
from uuid import UUID

import jwt
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.security import decode_access_token, digest_secret, is_expired
from app.database.session import get_db
from app.models.identity import AuthSession, User

STAFF_ROLES = {
    "admin",
    "super_admin",
    "product_manager",
    "inventory_manager",
    "order_manager",
    "customer_support",
    "finance_manager",
}


@dataclass
class AuthContext:
    user: User
    session: AuthSession


def _resolve_auth_context(db: Session, access_token: str | None) -> AuthContext | None:
    if not access_token:
        return None
    try:
        payload = decode_access_token(access_token)
        user_id = UUID(payload["sub"])
        session_id = UUID(payload["sid"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None
    session = db.scalar(
        select(AuthSession)
        .options(selectinload(AuthSession.user).selectinload(User.roles))
        .where(AuthSession.id == session_id, AuthSession.user_id == user_id)
    )
    if (
        not session
        or session.revoked_at is not None
        or is_expired(session.expires_at)
        or not session.user.is_active
    ):
        return None
    return AuthContext(session.user, session)


def get_auth_context(
    db: Annotated[Session, Depends(get_db)],
    access_token: Annotated[str | None, Cookie(alias="vael_access")] = None,
) -> AuthContext:
    context = _resolve_auth_context(db, access_token)
    if not context:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )
    return context


def get_optional_auth_context(
    db: Annotated[Session, Depends(get_db)],
    access_token: Annotated[str | None, Cookie(alias="vael_access")] = None,
) -> AuthContext | None:
    return _resolve_auth_context(db, access_token)


def require_csrf(
    request: Request,
    context: Annotated[AuthContext, Depends(get_auth_context)],
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> AuthContext:
    csrf_cookie = request.cookies.get("vael_csrf")
    if (
        not csrf_header
        or not csrf_cookie
        or csrf_header != csrf_cookie
        or digest_secret(csrf_header) != context.session.csrf_token_hash
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")
    return context


CurrentUser = Annotated[AuthContext, Depends(get_auth_context)]
OptionalUser = Annotated[AuthContext | None, Depends(get_optional_auth_context)]
CsrfUser = Annotated[AuthContext, Depends(require_csrf)]


def require_role(role_name: str) -> Callable:
    def dependency(context: CurrentUser) -> AuthContext:
        user_roles = {role.name for role in context.user.roles}
        if role_name not in user_roles and "super_admin" not in user_roles and "admin" not in user_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return context

    return dependency


def require_any_role(*allowed_roles: str, csrf: bool = False) -> Callable:
    allowed = set(allowed_roles) | {"admin", "super_admin"}

    def dependency_read(context: CurrentUser) -> AuthContext:
        user_roles = {role.name for role in context.user.roles}
        if not (user_roles & allowed):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return context

    def dependency_write(context: CsrfUser) -> AuthContext:
        user_roles = {role.name for role in context.user.roles}
        if not (user_roles & allowed):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return context

    return dependency_write if csrf else dependency_read
