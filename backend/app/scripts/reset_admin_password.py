"""Reset password for an existing administrator account and revoke active sessions.

Usage:
    python -m app.scripts.reset_admin_password
"""
from __future__ import annotations

from datetime import UTC, datetime
from getpass import getpass
import sys

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models.identity import AuthSession, User
from app.scripts.create_admin import ADMIN_ROLE_NAMES, _validate_password


def reset_existing_admin_password(
    db: Session,
    *,
    email: str,
    new_password: str,
    confirm_password: str,
) -> User:
    """Update password hash for an existing admin user and revoke all active sessions."""
    clean_email = email.strip().lower()
    _validate_password(new_password, confirm_password)

    user = db.scalar(
        select(User).options(selectinload(User.roles)).where(User.email == clean_email)
    )
    if not user:
        raise ValueError("Administrator account not found.")
    user_roles = {role.name for role in user.roles}
    if not (user_roles & set(ADMIN_ROLE_NAMES)):
        raise PermissionError("Refusing reset: target user does not hold an administrator role.")

    user.password_hash = hash_password(new_password)
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    db.flush()
    return user


def main() -> None:
    try:
        email = input("Administrator email: ")
        new_password = getpass("New admin password: ")
        confirm_password = getpass("Confirm new password: ")

        with SessionLocal() as db:
            with db.begin():
                user = reset_existing_admin_password(
                    db,
                    email=email,
                    new_password=new_password,
                    confirm_password=confirm_password,
                )
                updated_email = user.email
        print(f"Password updated and prior sessions revoked for {updated_email}.")
    except (ValueError, PermissionError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
