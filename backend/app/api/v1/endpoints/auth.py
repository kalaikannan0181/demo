from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import CsrfUser, CurrentUser, OptionalUser
from app.core.config import settings
from app.core.rate_limit import DEFAULT_POLICIES, extract_client_ip, rate_limiter
from app.core.security import digest_secret, hash_password, verify_password
from app.database.session import get_db
from app.models.commerce import Address
from app.models.identity import AuthSession
from app.schemas.auth import (
    AddressCreate,
    AddressRead,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    ProfileUpdate,
    RegistrationRequest,
    ResetPasswordRequest,
    UserRead,
)
from app.services.auth import (
    AccountDisabledError,
    AuthService,
    DuplicateAccountError,
    InvalidCredentialsError,
    SessionTokens,
    user_payload,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
Database = Annotated[Session, Depends(get_db)]


def client_ip(request: Request) -> str | None:
    return extract_client_ip(request)


def set_session_cookies(response: Response, tokens: SessionTokens, *, remember_me: bool = True) -> None:
    common = {"secure": settings.secure_cookies, "samesite": "lax"}
    access_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60 if remember_me else None
    refresh_age = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400 if remember_me else None
    response.set_cookie(
        "vael_access",
        tokens.access_token,
        httponly=True,
        max_age=access_age,
        path="/",
        **common,
    )
    response.set_cookie(
        "vael_refresh",
        tokens.refresh_token,
        httponly=True,
        max_age=refresh_age,
        path="/api/v1/auth",
        **common,
    )
    response.set_cookie(
        "vael_csrf",
        tokens.csrf_token,
        httponly=False,
        max_age=refresh_age,
        path="/",
        **common,
    )


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie("vael_access", path="/")
    response.delete_cookie("vael_refresh", path="/api/v1/auth")
    response.delete_cookie("vael_csrf", path="/")


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: RegistrationRequest, request: Request, response: Response, db: Database) -> UserRead:
    service = AuthService(db)
    try:
        user = service.register(data)
    except DuplicateAccountError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email address or mobile number already exists",
        ) from None
    tokens = service.issue_session(
        user, user_agent=request.headers.get("user-agent"), ip_address=client_ip(request)
    )
    set_session_cookies(response, tokens)
    return UserRead(**user_payload(user))


@router.post("/login", response_model=UserRead)
def login(data: LoginRequest, request: Request, response: Response, db: Database) -> UserRead:
    ip = client_ip(request) or "unknown"
    if settings.RATE_LIMIT_ENABLED:
        rl = rate_limiter.check(
            DEFAULT_POLICIES["auth_login"],
            f"login:{data.email.strip().lower()}:{ip}",
        )
        if not rl.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts for this account. Please retry shortly.",
                headers={"Retry-After": str(rl.retry_after)},
            )
    service = AuthService(db)
    try:
        user = service.authenticate(data.email, data.password)
    except AccountDisabledError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled. Contact VAEL support."
        ) from None
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        ) from None
    tokens = service.issue_session(
        user, user_agent=request.headers.get("user-agent"), ip_address=client_ip(request)
    )
    set_session_cookies(response, tokens, remember_me=data.remember_me)
    return UserRead(**user_payload(user))


@router.post("/refresh", response_model=UserRead)
def refresh(
    request: Request,
    response: Response,
    db: Database,
    refresh_token: Annotated[str | None, Cookie(alias="vael_refresh")] = None,
    csrf_cookie: Annotated[str | None, Cookie(alias="vael_csrf")] = None,
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> UserRead:
    if not refresh_token or not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session refresh failed")
    try:
        user, tokens = AuthService(db).rotate_session(
            refresh_token,
            csrf_header,
            user_agent=request.headers.get("user-agent"),
            ip_address=client_ip(request),
        )
    except InvalidCredentialsError:
        clear_session_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Session refresh failed"
        ) from None
    set_session_cookies(response, tokens)
    return UserRead(**user_payload(user))


@router.post("/logout", response_model=MessageResponse)
def logout(
    response: Response,
    db: Database,
    refresh_token: Annotated[str | None, Cookie(alias="vael_refresh")] = None,
    csrf_cookie: Annotated[str | None, Cookie(alias="vael_csrf")] = None,
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> MessageResponse:
    if refresh_token and (
        not csrf_cookie or not csrf_header or csrf_cookie != csrf_header
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed"
        )
    if csrf_cookie and csrf_header and refresh_token:
        session = db.scalar(
            select(AuthSession).where(
                AuthSession.refresh_token_hash == digest_secret(refresh_token),
                AuthSession.csrf_token_hash == digest_secret(csrf_header),
            )
        )
        if session:
            from datetime import UTC, datetime

            session.revoked_at = datetime.now(UTC)
            db.commit()
    clear_session_cookies(response)
    return MessageResponse(message="Signed out")


@router.get("/session")
def session_status(context: OptionalUser) -> dict:
    if not context:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": UserRead(**user_payload(context.user))}


@router.get("/me", response_model=UserRead)
def me(context: CurrentUser) -> UserRead:
    return UserRead(**user_payload(context.user))


@router.patch("/me", response_model=UserRead)
def update_profile(data: ProfileUpdate, context: CsrfUser, db: Database) -> UserRead:
    context.user.full_name = data.full_name.strip()
    context.user.phone = data.phone
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="That mobile number is already in use"
        ) from None
    db.refresh(context.user)
    return UserRead(**user_payload(AuthService(db).get_user(context.user.id)))


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    data: ChangePasswordRequest, context: CsrfUser, response: Response, db: Database
) -> MessageResponse:
    if not verify_password(data.current_password, context.user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    context.user.password_hash = hash_password(data.new_password)
    from datetime import UTC, datetime

    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == context.user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.commit()
    clear_session_cookies(response)
    return MessageResponse(message="Password changed. Sign in again.")


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(data: ForgotPasswordRequest, request: Request, db: Database) -> MessageResponse:
    AuthService(db).request_password_reset(data.email, client_ip(request))
    return MessageResponse(
        message="If the account is eligible and email delivery is available, reset instructions will arrive shortly."
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(data: ResetPasswordRequest, db: Database) -> MessageResponse:
    try:
        AuthService(db).reset_password(data.token, data.password)
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="The reset link is invalid or has expired"
        ) from None
    return MessageResponse(message="Password reset complete. You can now sign in.")


@router.get("/addresses", response_model=list[AddressRead])
def list_addresses(context: CurrentUser, db: Database) -> list[AddressRead]:
    addresses = db.scalars(
        select(Address).where(Address.user_id == context.user.id).order_by(Address.is_default.desc())
    )
    return [AddressRead.model_validate(item) for item in addresses]


@router.post("/addresses", response_model=AddressRead, status_code=status.HTTP_201_CREATED)
def create_address(data: AddressCreate, context: CsrfUser, db: Database) -> AddressRead:
    if data.is_default:
        db.execute(
            update(Address).where(Address.user_id == context.user.id).values(is_default=False)
        )
    address = Address(user_id=context.user.id, **data.model_dump())
    db.add(address)
    db.commit()
    db.refresh(address)
    return AddressRead.model_validate(address)


@router.put("/addresses/{address_id}", response_model=AddressRead)
def update_address(
    address_id: UUID, data: AddressCreate, context: CsrfUser, db: Database
) -> AddressRead:
    address = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == context.user.id)
    )
    if not address:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    if data.is_default:
        db.execute(
            update(Address)
            .where(Address.user_id == context.user.id, Address.id != address.id)
            .values(is_default=False)
        )
    for key, value in data.model_dump().items():
        setattr(address, key, value)
    db.commit()
    db.refresh(address)
    return AddressRead.model_validate(address)


@router.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(address_id: UUID, context: CsrfUser, db: Database) -> Response:
    address = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == context.user.id)
    )
    if not address:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    db.delete(address)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This address is referenced by an existing order and cannot be deleted.",
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
