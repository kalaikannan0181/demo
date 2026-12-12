"""One-time interactive bootstrap script for the first SUPER_ADMIN account.

Usage:
    python -m app.scripts.create_admin
"""
from __future__ import annotations

from getpass import getpass
import re
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models.identity import Role, User

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ADMIN_ROLE_NAMES = ("super_admin", "admin")


def _validate_password(password: str, confirm_password: str) -> None:
    if password != confirm_password:
        raise ValueError("Passwords do not match.")
    if (
        len(password) < 10
        or not any(ch.isalpha() for ch in password)
        or not any(ch.isdigit() for ch in password)
    ):
        raise ValueError("Password must be at least 10 characters and include letters and numbers.")


def bootstrap_super_admin(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
    phone: str | None = None,
) -> User:
    """Create the initial super_admin user inside a transaction if no admin exists yet."""
    clean_name = full_name.strip()
    clean_email = email.strip().lower()
    clean_phone = phone.strip() if phone and phone.strip() else None

    if len(clean_name) < 2:
        raise ValueError("Full name must be at least 2 characters.")
    if not EMAIL_RE.match(clean_email):
        raise ValueError("Please provide a valid email address.")
    _validate_password(password, confirm_password)

    existing_admin = db.scalar(
        select(User.id).join(User.roles).where(Role.name.in_(ADMIN_ROLE_NAMES)).limit(1)
    )
    if existing_admin is not None:
        raise RuntimeError(
            "An administrator account already exists. Duplicate admin bootstrap is blocked. "
            "Use 'python -m app.scripts.reset_admin_password' to rotate an admin password."
        )

    if db.scalar(select(User.id).where(User.email == clean_email)):
        raise ValueError("An account with that email already exists.")
    if clean_phone and db.scalar(select(User.id).where(User.phone == clean_phone)):
        raise ValueError("An account with that mobile number already exists.")

    super_admin_role = db.scalar(select(Role).where(Role.name == "super_admin"))
    if not super_admin_role:
        super_admin_role = Role(name="super_admin")
        db.add(super_admin_role)
        db.flush()

    admin_user = User(
        full_name=clean_name,
        email=clean_email,
        phone=clean_phone,
        password_hash=hash_password(password),
        is_active=True,
        is_verified=True,
        roles=[super_admin_role],
    )
    db.add(admin_user)
    db.flush()
    return admin_user


def main() -> None:
    try:
        full_name = input("Admin full name: ")
        email = input("Admin email: ")
        phone = input("Admin mobile number (optional, Enter to skip): ")
        password = getpass("Admin password: ")
        confirm_password = getpass("Confirm password: ")

        with SessionLocal() as db:
            with db.begin():
                user = bootstrap_super_admin(
                    db,
                    full_name=full_name,
                    email=email,
                    password=password,
                    confirm_password=confirm_password,
                    phone=phone,
                )
                created_email = user.email
        print(f"SUPER_ADMIN account created successfully for {created_email}.")
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
