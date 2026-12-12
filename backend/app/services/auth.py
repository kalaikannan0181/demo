from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.security import (
    create_access_token,
    digest_secret,
    hash_password,
    is_expired,
    new_secret,
    verify_password,
)
from app.models.identity import AuthSession, PasswordResetToken, Role, User
from app.schemas.auth import RegistrationRequest
from app.services.email import send_password_reset


class DuplicateAccountError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


class AccountDisabledError(Exception):
    pass


@dataclass
class SessionTokens:
    access_token: str
    refresh_token: str
    csrf_token: str
    session: AuthSession


def user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "is_verified": user.is_verified,
        "roles": [role.name for role in user.roles],
        "created_at": user.created_at,
    }


class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def register(self, data: RegistrationRequest) -> User:
        role = self.db.scalar(select(Role).where(Role.name == "customer"))
        if not role:
            role = Role(name="customer")
            self.db.add(role)
        user = User(
            full_name=data.full_name.strip(),
            email=data.email.lower(),
            phone=data.phone,
            password_hash=hash_password(data.password),
            roles=[role],
        )
        self.db.add(user)
        try:
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            raise DuplicateAccountError from error
        self.db.refresh(user)
        return self.get_user(user.id)

    def authenticate(self, email: str, password: str) -> User:
        user = self.db.scalar(
            select(User)
            .options(selectinload(User.roles))
            .where(User.email == email.lower())
        )
        if not user or not verify_password(password, user.password_hash):
            raise InvalidCredentialsError
        if not user.is_active:
            raise AccountDisabledError
        user.last_login_at = datetime.now(UTC)
        self.db.commit()
        return user

    def get_user(self, user_id: UUID) -> User:
        user = self.db.scalar(
            select(User).options(selectinload(User.roles)).where(User.id == user_id)
        )
        if not user:
            raise InvalidCredentialsError
        return user

    def issue_session(
        self,
        user: User,
        *,
        user_agent: str | None,
        ip_address: str | None,
        rotated_from_id: UUID | None = None,
    ) -> SessionTokens:
        refresh = new_secret()
        csrf = new_secret()
        session = AuthSession(
            user_id=user.id,
            refresh_token_hash=digest_secret(refresh),
            csrf_token_hash=digest_secret(csrf),
            expires_at=datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            rotated_from_id=rotated_from_id,
            user_agent=(user_agent or "")[:300] or None,
            ip_address=ip_address,
        )
        self.db.add(session)
        self.db.flush()
        access = create_access_token(
            user_id=user.id,
            session_id=session.id,
            roles=[role.name for role in user.roles],
        )
        self.db.commit()
        return SessionTokens(access, refresh, csrf, session)

    def rotate_session(
        self, refresh: str, csrf: str, *, user_agent: str | None, ip_address: str | None
    ) -> tuple[User, SessionTokens]:
        session = self.db.scalar(
            select(AuthSession)
            .options(selectinload(AuthSession.user).selectinload(User.roles))
            .where(AuthSession.refresh_token_hash == digest_secret(refresh))
            .with_for_update()
        )
        now = datetime.now(UTC)
        if (
            not session
            or session.revoked_at is not None
            or is_expired(session.expires_at)
            or session.csrf_token_hash != digest_secret(csrf)
            or not session.user.is_active
        ):
            raise InvalidCredentialsError
        session.revoked_at = now
        tokens = self.issue_session(
            session.user,
            user_agent=user_agent,
            ip_address=ip_address,
            rotated_from_id=session.id,
        )
        return session.user, tokens

    def request_password_reset(self, email: str, request_ip: str | None) -> bool:
        user = self.db.scalar(select(User).where(User.email == email.lower(), User.is_active.is_(True)))
        if not user:
            return False
        raw_token = new_secret()
        record = PasswordResetToken(
            user_id=user.id,
            token_hash=digest_secret(raw_token),
            expires_at=datetime.now(UTC)
            + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
            request_ip=request_ip,
        )
        self.db.add(record)
        self.db.commit()
        return send_password_reset(email=user.email, full_name=user.full_name, token=raw_token)

    def reset_password(self, raw_token: str, new_password: str) -> None:
        token = self.db.scalar(
            select(PasswordResetToken)
            .where(PasswordResetToken.token_hash == digest_secret(raw_token))
            .with_for_update()
        )
        now = datetime.now(UTC)
        if not token or token.used_at is not None or is_expired(token.expires_at):
            raise InvalidCredentialsError
        user = self.db.get(User, token.user_id)
        if not user or not user.is_active:
            raise InvalidCredentialsError
        user.password_hash = hash_password(new_password)
        token.used_at = now
        self.db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        self.db.commit()
