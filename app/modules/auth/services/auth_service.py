"""
Auth service — all business logic lives here, controllers stay thin.

Responsibilities:
  - register()           create user + send verification email
  - verify_email()       consume token, mark user verified
  - login()              validate credentials, return user
  - request_password_reset()   generate token + send email
  - reset_password()     consume token, set new password
  - get_user_by_email()  lookup helper
  - seed_roles()         idempotent role/permission bootstrapping
"""
from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import click
from flask import current_app, url_for

from app.extensions import db
from app.core.event_bus import bus
from app.modules.auth.commands import cli_group
from app.modules.auth.models.user import User
from app.modules.auth.models.role import Permission, Role, RoleType

logger = logging.getLogger(__name__)

# Token TTLs
_VERIFY_TTL_HOURS = 24
_RESET_TTL_MINUTES = 30


# ── Registration ──────────────────────────────────────────────────────────────

def register(email: str, password: str, **extra) -> User:
    """
    Create a new unverified user and fire a verification email.
    Raises ValueError on duplicate email or weak password.
    """
    email = email.lower().strip()

    if get_user_by_email(email):
        raise ValueError("An account with this email already exists.")

    user = User(email=email, **extra)
    user.set_password(password)
    user.verification_token   = _make_token()
    user.verification_sent_at = datetime.now(timezone.utc)

    db.session.add(user)
    db.session.flush()          # get UUID before commit

    # Assign default role
    default_role = Role.query.filter_by(name="user").first()
    if default_role:
        user.add_role(default_role)

    db.session.commit()

    _send_verification_email(user)
    bus.emit("auth.user_registered", user_id=str(user.id), email=user.email)

    logger.info("New user registered: %s", user.email)
    return user


# ── Email verification ────────────────────────────────────────────────────────

def verify_email(token: str) -> User:
    """
    Consume a verification token.
    Raises ValueError if token is invalid or expired.
    """
    user = User.query.filter_by(verification_token=token, is_deleted=False).first()

    if not user:
        raise ValueError("Invalid or already-used verification link.")

    now = datetime.now(timezone.utc)
    sent = user.verification_sent_at

    if sent.tzinfo is None:
        sent = sent.replace(tzinfo=timezone.utc)
    if now > sent + timedelta(hours=_VERIFY_TTL_HOURS):
        raise ValueError("Verification link has expired. Request a new one.")

    user.is_verified        = True
    user.verification_token = None
    user.updated_at         = datetime.now(timezone.utc)
    db.session.commit()

    bus.emit("auth.email_verified", user_id=str(user.id))
    logger.info("Email verified for: %s", user.email)
    return user


def resend_verification(email: str) -> None:
    """Re-send verification email to an unverified address."""
    user = get_user_by_email(email)
    if not user or user.is_verified:
        return                  # silent — don't leak whether the email exists

    user.verification_token   = _make_token()
    user.verification_sent_at = datetime.now(timezone.utc)
    db.session.commit()
    _send_verification_email(user)


# ── Login ─────────────────────────────────────────────────────────────────────

def login(email: str, password: str) -> User:
    """
    Validate credentials.
    Raises ValueError with a generic message on any failure
    (prevents user enumeration via error messages).
    """
    _GENERIC = "Invalid email or password."
    user = get_user_by_email(email.lower().strip())

    if not user or not user.is_active or user.is_deleted:
        raise ValueError(_GENERIC)

    if not user.check_password(password):
        raise ValueError(_GENERIC)

    if not user.is_verified:
        raise ValueError("Please verify your email before logging in.")

    bus.emit("auth.user_logged_in", user_id=str(user.id))
    return user


# ── Password reset ────────────────────────────────────────────────────────────

def request_password_reset(email: str) -> None:
    """
    Generate a reset token and send it by email.
    Always returns silently — never leaks whether the email exists.
    """
    user = get_user_by_email(email.lower().strip())
    if not user or not user.is_active or user.is_deleted:
        return

    user.reset_token    = _make_token()
    user.reset_token_at = datetime.now(timezone.utc)
    db.session.commit()
    _send_reset_email(user)
    logger.info("Password reset requested for: %s", user.email)


def reset_password(token: str, new_password: str) -> User:
    """
    Consume a reset token and set the new password.
    Raises ValueError if token is invalid or expired.
    """
    user = User.query.filter_by(reset_token=token, is_deleted=False).first()

    if not user or not user.reset_token_at:
        raise ValueError("Invalid or already-used reset link.")

    now = datetime.now(timezone.utc)
    reset_at = user.reset_token_at
    if reset_at.tzinfo is None:
        reset_at = reset_at.replace(tzinfo=timezone.utc)
    if now > reset_at + timedelta(minutes=_RESET_TTL_MINUTES):
        raise ValueError("Reset link has expired. Please request a new one.")

    user.set_password(new_password)
    user.reset_token    = None
    user.reset_token_at = None
    db.session.commit()

    bus.emit("auth.password_reset", user_id=str(user.id))
    logger.info("Password reset completed for: %s", user.email)
    return user


# ── Lookup helpers ────────────────────────────────────────────────────────────

def get_user_by_email(email: str) -> Optional[User]:
    return User.query.filter_by(email=email.lower().strip(), is_deleted=False).first()


# ── Role / permission seeding ─────────────────────────────────────────────────

def seed_roles() -> None:
    """
    Idempotent bootstrap of default roles and permissions.
    Call via: flask auth seed-roles
    Safe to run multiple times.
    """
    # Define default permissions  (resource:action convention)
    default_permissions = [
        ("users:read",    "View user profiles"),
        ("users:write",   "Create and edit users"),
        ("users:delete",  "Soft-delete users"),
        ("roles:manage",  "Manage roles and permissions"),
        ("admin:access",  "Access the admin panel"),
        ("logs:read",     "View system logs"),
    ]

    perms: dict[str, Permission] = {}
    for name, desc in default_permissions:
        p = Permission.query.filter_by(name=name).first()
        if not p:
            p = Permission.create(name=name, description=desc)
        perms[name] = p

    # Define roles and which permissions they carry
    role_map = {
        "user":  (RoleType.user,  ["users:read"]),
        "editor": (RoleType.user, ["users:read", "users:write"]),
        "admin": (RoleType.admin, list(perms.keys())),
    }

    for role_name, (role_type, perm_names) in role_map.items():
        role = Role.query.filter_by(name=role_name).first()
        if not role:
            role = Role.create(name=role_name, type=role_type)
        else:
            role.type = role_type   # update type if role already exists
        for pname in perm_names:
            role.grant(perms[pname])

    db.session.commit()
    logger.info("Roles and permissions seeded.")


# ── Internal helpers ──────────────────────────────────────────────────────────

def _make_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def _send_verification_email(user: User) -> None:
    """
    Emit an event so a mailer module can handle the actual sending.
    This keeps the auth module decoupled from any mail library.
    """
    with current_app.app_context():
        verify_url = url_for(
            "auth.verify_email",
            token=user.verification_token,
            _external=True,
        )
    bus.emit(
        "auth.send_verification_email",
        to=user.email,
        name=user.full_name,
        url=verify_url,
    )


def _send_reset_email(user: User) -> None:
    with current_app.app_context():
        reset_url = url_for(
            "auth.reset_password_form",
            token=user.reset_token,
            _external=True,
        )
    bus.emit(
        "auth.send_reset_email",
        to=user.email,
        name=user.full_name,
        url=reset_url,
    )