"""
Role & Permission models.

Many-to-many:  User ←→ Role ←→ Permission
Association tables use plain SQLAlchemy Table (no ORM class needed).
"""
from __future__ import annotations

from sqlalchemy import Column, ForeignKey, String, Table, Text
from sqlalchemy.dialects.postgresql import UUID

from app.models.base import BaseModel
from app.extensions import db
import enum
from sqlalchemy import Enum as SAEnum

class RoleType(enum.Enum):
    admin = "admin"
    user  = "user"

# ── Association tables ────────────────────────────────────────────────────────

user_roles = Table(
    "user_roles",
    db.metadata,
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)

role_permissions = Table(
    "role_permissions",
    db.metadata,
    Column("role_id",       UUID(as_uuid=True), ForeignKey("roles.id",       ondelete="CASCADE"), primary_key=True),
    Column("permission_id", UUID(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


# ── Role ──────────────────────────────────────────────────────────────────────

class Role(BaseModel):
    """
    A named role (e.g. 'admin', 'editor', 'viewer').
    Roles are assigned to users and carry a set of permissions.
    """
    __tablename__ = "roles"

    name        = Column(String(64),  unique=True, nullable=False, index=True)
    description = Column(Text,        nullable=True)

    type        = Column(
        SAEnum(RoleType, name="role_type"),
        nullable=False,
        default=RoleType.user,
        server_default="user",
        index=True,
        comment="admin = access to admin panel, user = regular access.",
    )

    users = db.relationship(
        "User",
        secondary="user_roles",
        back_populates="roles",
        lazy="dynamic",
    )
    permissions = db.relationship(
        "Permission",
        secondary="role_permissions",
        back_populates="roles",
        lazy="selectin",
    )

    _fillable_fields = {"name", "description", "type"}
    _hidden_fields   = {"deleted_by", "updated_by"}

    def grant(self, permission: Permission) -> None:
        if permission not in self.permissions:
            self.permissions.append(permission)

    def revoke(self, permission: Permission) -> None:
        if permission in self.permissions:
            self.permissions.remove(permission)

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


# ── Permission ────────────────────────────────────────────────────────────────

class Permission(BaseModel):
    """
    A granular permission (e.g. 'users:read', 'users:write', 'billing:manage').
    Convention:  '<resource>:<action>'
    """
    __tablename__ = "permissions"

    name        = Column(String(128), unique=True, nullable=False, index=True)
    description = Column(Text,        nullable=True)

    roles = db.relationship(
        "Role",
        secondary="role_permissions",
        back_populates="permissions",
        lazy="dynamic",
    )

    _fillable_fields = {"name", "description"}
    _hidden_fields   = {"deleted_by", "updated_by"}

    def __repr__(self) -> str:
        return f"<Permission {self.name}>"
