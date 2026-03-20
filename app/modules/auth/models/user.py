"""
User model.

Extends BaseModel — inherits:
  - UUID primary key
  - Soft delete + audit trail (created_at, updated_at, created_by …)
  - save() / create() / get_by_id() / get_or_404() helpers
  - to_dict() / from_dict() with _fillable_fields whitelist
  - Optimistic locking via version counter
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Column, DateTime, String, Text
from werkzeug.security import check_password_hash, generate_password_hash
from flask_login import UserMixin

from app.models.base import BaseModel
from app.extensions import db
from app.modules.auth.models.role import RoleType

if TYPE_CHECKING:
    from app.modules.auth.models.role import Role


class User(UserMixin, BaseModel):
    __tablename__ = "users"

    # ── Identity ──────────────────────────────────────────────────────────────
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)

    # ── Profile ───────────────────────────────────────────────────────────────
    first_name = Column(String(100), nullable=True)
    last_name  = Column(String(100), nullable=True)
    avatar_url = Column(String(500), nullable=True)

    # ── Email verification ────────────────────────────────────────────────────
    is_verified          = Column(Boolean, default=False, nullable=False, server_default="false")
    verification_token   = Column(String(128), nullable=True, index=True)
    verification_sent_at = Column(DateTime(timezone=True), nullable=True)

    # ── Password reset ────────────────────────────────────────────────────────
    reset_token      = Column(String(128), nullable=True, index=True)
    reset_token_at   = Column(DateTime(timezone=True), nullable=True)

    # ── Status ────────────────────────────────────────────────────────────────
    is_active = Column(Boolean, default=True, nullable=False, server_default="true")

    # ── Relationships ─────────────────────────────────────────────────────────
    roles = db.relationship(
        "Role",
        secondary="user_roles",
        back_populates="users",
        lazy="selectin",
    )

    # ── Mass-assignment whitelist ─────────────────────────────────────────────
    _fillable_fields = {"email", "first_name", "last_name", "avatar_url"}
    _hidden_fields   = {"password_hash", "verification_token", "reset_token",
                        "deleted_by", "updated_by"}

    # ── Password ──────────────────────────────────────────────────────────────
    def set_password(self, raw: str) -> None:
        if len(raw) < 8:
            raise ValueError("Password must be at least 8 characters.")
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password_hash, raw)

    # ── Flask-Login interface ─────────────────────────────────────────────────
    def get_id(self) -> str:
        return str(self.id)

    @property
    def is_authenticated(self) -> bool:
        return not self.is_deleted and self.is_active

    # ── Role / permission helpers ─────────────────────────────────────────────
    def has_role(self, *role_names: str) -> bool:
        """True if the user has ANY of the given roles."""
        user_roles = {r.name for r in self.roles}
        return bool(user_roles & set(role_names))

    def has_permission(self, *perm_names: str) -> bool:
        """True if any of the user's roles grants ANY of the given permissions."""
        for role in self.roles:
            role_perms = {p.name for p in role.permissions}
            if role_perms & set(perm_names):
                return True
        return False

    def add_role(self, role: Role) -> None:
        if role not in self.roles:
            self.roles.append(role)

    def remove_role(self, role: Role) -> None:
        if role in self.roles:
            self.roles.remove(role)

    # ── Computed ──────────────────────────────────────────────────────────────
    @property
    def full_name(self) -> str:
        parts = filter(None, [self.first_name, self.last_name])
        return " ".join(parts) or self.email
    
    @property
    def is_admin(self) -> bool:
        """True if the user has at least one admin-type role."""
        from app.modules.auth.models.role import RoleType
        return any(r.type == RoleType.admin for r in self.roles)
    
    def __repr__(self) -> str:
        return f"<User {self.email} verified={self.is_verified}>"
