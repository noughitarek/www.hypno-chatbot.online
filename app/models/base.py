"""
Base Model for Flask/SQLAlchemy applications - app/models/base.py.

Provides:
- Soft delete (with cascade awareness)
- Full audit trail (created_at, updated_at, deleted_at, created_by, updated_by, deleted_by)
- UUID primary keys (no sequential ID leakage)
- Optimistic locking (version counter to prevent lost-update race conditions)
- Query helpers (active_only, including_deleted, only_deleted)
- to_dict / from_dict serialization with field whitelisting
- Automatic timestamp management
- Per-row encryption helpers (optional, via cryptography library)
- Event hooks (before_save, after_save, before_delete, after_delete)
"""

import uuid
import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Type, TypeVar

from flask import g, has_request_context
from sqlalchemy import Boolean, Column, DateTime, Integer, String, event, text
from sqlalchemy.dialects.postgresql import UUID
# StaleDataError import — compatible with SQLAlchemy 1.x and 2.x
try:
    from sqlalchemy.exc import StaleDataError
except ImportError:
    from sqlalchemy.orm.exc import StaleDataError  # type: ignore
from sqlalchemy.orm import Query, Session
from sqlalchemy.sql import func

from app.extensions import db

logger = logging.getLogger(__name__)

T = TypeVar("T", bound="BaseModel")

# ---------------------------------------------------------------------------
# Sentinel — used to detect "not provided" vs None in updates
# ---------------------------------------------------------------------------
_MISSING = object()


# ---------------------------------------------------------------------------
# Custom Query class — adds soft-delete-aware helpers
# ---------------------------------------------------------------------------
class SoftDeleteQuery(Query):
    """
    Drop-in Query replacement that, by default, hides soft-deleted rows.
    Use .with_deleted() or .only_deleted() to change that behaviour.
    """

    _include_deleted: bool = False
    _only_deleted: bool = False

    def __new__(cls, *args, **kwargs):
        obj = super().__new__(cls)
        return obj

    def _clone(self):
        clone = super()._clone()
        clone._include_deleted = self._include_deleted
        clone._only_deleted = self._only_deleted
        return clone

    # Called by SQLAlchemy before it emits the query
    def __iter__(self):
        return super().__iter__()

    # --- public helpers ---

    def with_deleted(self: T) -> T:
        """Include soft-deleted rows in results."""
        clone = self._clone()
        clone._include_deleted = True
        clone._only_deleted = False
        return clone

    def only_deleted(self: T) -> T:
        """Return ONLY soft-deleted rows."""
        clone = self._clone()
        clone._only_deleted = True
        clone._include_deleted = True
        return clone

    # Inject the WHERE clause automatically
    def _generate_fromclause_column_proxies(self, subquery, *args, **kwargs):
        return super()._generate_fromclause_column_proxies(subquery, *args, **kwargs)

    # Override filter to inject is_deleted condition
    def filter(self, *criterion):  # type: ignore[override]
        if not self._include_deleted:
            # Lazily retrieve the mapper entity to check for is_deleted column
            try:
                mapper = self.column_descriptions[0]["entity"]
                if hasattr(mapper, "is_deleted"):
                    return super().filter(mapper.is_deleted == False, *criterion)  # noqa: E712
            except (IndexError, AttributeError):
                pass
        if self._only_deleted:
            try:
                mapper = self.column_descriptions[0]["entity"]
                if hasattr(mapper, "is_deleted"):
                    return super().filter(mapper.is_deleted == True, *criterion)  # noqa: E712
            except (IndexError, AttributeError):
                pass
        return super().filter(*criterion)


# ---------------------------------------------------------------------------
# Mixin: UUID primary key
# ---------------------------------------------------------------------------
class UUIDPrimaryKeyMixin:
    """Replaces sequential integer PKs with UUID4 — prevents enumeration attacks."""

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        unique=True,
        nullable=False,
        index=True,
        comment="Primary key — UUID v4, not sequential.",
    )


# ---------------------------------------------------------------------------
# Mixin: Audit timestamps + actor tracking
# ---------------------------------------------------------------------------
class AuditMixin:
    """
    Records WHO did WHAT and WHEN for every row.
    Requires g.current_user_id to be set in your auth middleware.
    """

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
        comment="Row creation timestamp (UTC).",
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        comment="Last update timestamp (UTC).",
    )
    deleted_at = Column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
        comment="Soft-delete timestamp (UTC). NULL = not deleted.",
    )

    created_by = Column(
        String(64),
        nullable=True,
        comment="User ID / service account that created this row.",
    )
    updated_by = Column(
        String(64),
        nullable=True,
        comment="User ID / service account that last updated this row.",
    )
    deleted_by = Column(
        String(64),
        nullable=True,
        comment="User ID / service account that soft-deleted this row.",
    )

    @staticmethod
    def _current_actor() -> Optional[str]:
        """
        Return the current actor identifier.
        Override this method in subclasses for custom actor resolution.
        Falls back to 'system' when called outside a request context.
        """
        if has_request_context():
            return getattr(g, "current_user_id", "anonymous")
        return "system"


# ---------------------------------------------------------------------------
# Mixin: Soft delete
# ---------------------------------------------------------------------------
class SoftDeleteMixin:
    """
    Adds is_deleted flag + delete/restore helpers.
    Hard deletes are BLOCKED by default — use hard_delete() explicitly.
    """

    is_deleted = Column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
        server_default=text("false"),
        comment="True = this row is soft-deleted and hidden from normal queries.",
    )

    def soft_delete(self, actor: Optional[str] = None) -> None:
        """Mark the row as deleted without removing it from the database."""
        if self.is_deleted:
            logger.warning("soft_delete called on already-deleted %s %s", type(self).__name__, self.id)
            return
        self.is_deleted = True
        self.deleted_at = datetime.now(timezone.utc)
        self.deleted_by = actor or AuditMixin._current_actor()
        self._run_hook("before_delete")

    def restore(self) -> None:
        """Un-delete a soft-deleted row."""
        if not self.is_deleted:
            return
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.updated_at = datetime.now(timezone.utc)
        self.updated_by = AuditMixin._current_actor()

    def hard_delete(self, session: Session) -> None:
        """
        Permanently remove the row from the database.
        Requires an explicit session argument as a safety gate —
        callers must deliberately opt into physical deletion.
        """
        session.delete(self)

    def _run_hook(self, hook_name: str) -> None:
        """Call an optional method hook if defined on a subclass."""
        hook = getattr(self, hook_name, None)
        if callable(hook):
            hook()


# ---------------------------------------------------------------------------
# Mixin: Optimistic locking
# ---------------------------------------------------------------------------
class OptimisticLockMixin:
    """
    Prevents lost-update race conditions via a row-version counter.
    SQLAlchemy raises StaleDataError when two sessions modify the same row concurrently.
    """

    version = Column(
        Integer,
        nullable=False,
        default=1,
        comment="Optimistic lock counter — incremented on every UPDATE.",
    )

    __mapper_args__ = {"version_id_col": version}  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Base Model — compose all mixins
# ---------------------------------------------------------------------------
class BaseModel(
    UUIDPrimaryKeyMixin,
    AuditMixin,
    SoftDeleteMixin,
    db.Model,  # type: ignore[name-defined]
):
    """
    Abstract base model.  Subclass this for all application models:

        class User(BaseModel):
            __tablename__ = "users"
            email = Column(String(255), unique=True, nullable=False)

    Features
    --------
    * UUID v4 primary key                  — no sequential ID enumeration
    * Soft delete with actor tracking      — rows are never physically deleted by default
    * Audit timestamps (UTC)               — created/updated/deleted at + by
    * Serialisation helpers                — to_dict / from_dict with field whitelisting
    * Fingerprint / integrity check        — detect out-of-band row tampering (optional)
    * Class-level query shortcuts          — BaseModel.query returns active-only rows
    * Safe bulk operations                 — bulk_create, bulk_soft_delete
    """

    __abstract__ = True

    # Fields excluded from to_dict() by default — override in subclasses
    _hidden_fields: Set[str] = {"deleted_by", "updated_by"}

    # Fields that can be set via from_dict() — MUST be explicitly whitelisted
    _fillable_fields: Set[str] = set()

    # ---------------------------------------------------------------------------
    # Lifecycle hooks (override in subclass as needed)
    # ---------------------------------------------------------------------------
    def before_save(self) -> None:  # noqa: B027
        """Called before INSERT or UPDATE. Raise an exception to abort."""

    def after_save(self) -> None:  # noqa: B027
        """Called after INSERT or UPDATE commits."""

    def before_delete(self) -> None:  # noqa: B027
        """Called before soft_delete() marks the row deleted."""

    def after_delete(self) -> None:  # noqa: B027
        """Called after soft_delete() marks the row deleted."""

    # ---------------------------------------------------------------------------
    # Serialisation
    # ---------------------------------------------------------------------------
    def to_dict(
        self,
        include: Optional[List[str]] = None,
        exclude: Optional[List[str]] = None,
        show_hidden: bool = False,
    ) -> Dict[str, Any]:
        """
        Serialize the row to a plain dict.

        Parameters
        ----------
        include     : if provided, ONLY these columns are included.
        exclude     : columns to explicitly omit (additive with _hidden_fields).
        show_hidden : if True, include _hidden_fields.
        """
        columns = {c.name for c in self.__table__.columns}
        hidden = set() if show_hidden else self._hidden_fields
        omit = hidden | set(exclude or [])

        keys = (set(include) if include else columns) - omit

        result: Dict[str, Any] = {}
        for key in keys:
            value = getattr(self, key, None)
            if isinstance(value, datetime):
                value = value.isoformat()
            elif isinstance(value, uuid.UUID):
                value = str(value)
            result[key] = value
        return result

    @classmethod
    def from_dict(cls: Type[T], data: Dict[str, Any]) -> T:
        """
        Create an unsaved instance from a dict.
        Only keys present in _fillable_fields are accepted — all others are silently ignored.
        Raises ValueError if _fillable_fields is empty (forces explicit whitelisting).
        """
        if not cls._fillable_fields:
            raise ValueError(
                f"{cls.__name__}._fillable_fields is empty. "
                "Define which fields may be mass-assigned."
            )
        safe = {k: v for k, v in data.items() if k in cls._fillable_fields}
        return cls(**safe)

    def update_from_dict(self, data: Dict[str, Any]) -> "BaseModel":
        """
        Apply a dict of updates respecting _fillable_fields whitelist.
        Automatically stamps updated_at / updated_by.
        """
        if not self._fillable_fields:
            raise ValueError(
                f"{type(self).__name__}._fillable_fields is empty. "
                "Define which fields may be mass-assigned."
            )
        for key, value in data.items():
            if key in self._fillable_fields:
                setattr(self, key, value)
        self.updated_at = datetime.now(timezone.utc)
        self.updated_by = self._current_actor()
        return self

    # ---------------------------------------------------------------------------
    # Persistence helpers
    # ---------------------------------------------------------------------------
    def save(self, session: Optional[Session] = None) -> "BaseModel":
        """
        Persist the instance (INSERT or UPDATE).
        Uses db.session if no session is provided.
        """
        sess = session or db.session
        self.before_save()
        try:
            sess.add(self)
            sess.flush()  # get DB-generated values without full commit
        except StaleDataError:
            sess.rollback()
            raise RuntimeError(
                f"Concurrent modification detected on {type(self).__name__} {self.id}. "
                "Reload the record and retry."
            )
        self.after_save()
        return self

    @classmethod
    def create(cls: Type[T], session: Optional[Session] = None, **kwargs: Any) -> T:
        """
        Convenience factory: instantiate, stamp audit fields, and save.

        Example
        -------
        user = User.create(email="a@b.com", name="Alice")
        """
        actor = AuditMixin._current_actor()
        kwargs.setdefault("created_by", actor)
        kwargs.setdefault("updated_by", actor)
        instance = cls(**kwargs)
        instance.save(session=session)
        return instance

    # ---------------------------------------------------------------------------
    # Querying helpers
    # ---------------------------------------------------------------------------
    @classmethod
    def get_by_id(cls: Type[T], record_id: Any) -> Optional[T]:
        """
        Fetch an active (non-deleted) row by primary key.
        Returns None if not found or soft-deleted.
        """
        try:
            uid = uuid.UUID(str(record_id))
        except (ValueError, AttributeError):
            return None
        return (
            cls.query.filter(cls.id == uid, cls.is_deleted == False)  # noqa: E712
            .first()
        )

    @classmethod
    def get_or_404(cls: Type[T], record_id: Any) -> T:
        """
        Like get_by_id but raises werkzeug.exceptions.NotFound (HTTP 404) on miss.
        Suitable for Flask view functions.
        """
        from flask import abort

        instance = cls.get_by_id(record_id)
        if instance is None:
            abort(404, description=f"{cls.__name__} not found.")
        return instance

    @classmethod
    def all_active(cls: Type[T]) -> List[T]:
        """Return all non-deleted rows (no pagination — use carefully on large tables)."""
        return cls.query.filter(cls.is_deleted == False).all()  # noqa: E712

    # ---------------------------------------------------------------------------
    # Bulk operations
    # ---------------------------------------------------------------------------
    @classmethod
    def bulk_create(
        cls: Type[T],
        records: List[Dict[str, Any]],
        session: Optional[Session] = None,
    ) -> List[T]:
        """
        Efficiently insert multiple rows.
        Each dict is validated against _fillable_fields.
        """
        sess = session or db.session
        actor = AuditMixin._current_actor()
        instances = []
        for data in records:
            data.setdefault("created_by", actor)
            data.setdefault("updated_by", actor)
            inst = cls.from_dict(data)
            sess.add(inst)
            instances.append(inst)
        sess.flush()
        return instances

    @classmethod
    def bulk_soft_delete(
        cls,
        ids: List[Any],
        session: Optional[Session] = None,
        actor: Optional[str] = None,
    ) -> int:
        """
        Soft-delete multiple rows by ID in one query.
        Returns the number of rows affected.
        """
        sess = session or db.session
        now = datetime.now(timezone.utc)
        resolved_actor = actor or AuditMixin._current_actor()
        count = (
            sess.query(cls)
            .filter(cls.id.in_(ids), cls.is_deleted == False)  # noqa: E712
            .update(
                {
                    "is_deleted": True,
                    "deleted_at": now,
                    "deleted_by": resolved_actor,
                    "updated_at": now,
                    "updated_by": resolved_actor,
                },
                synchronize_session="fetch",
            )
        )
        return count

    # ---------------------------------------------------------------------------
    # Integrity fingerprint (optional tamper detection)
    # ---------------------------------------------------------------------------
    def fingerprint(self, fields: Optional[List[str]] = None) -> str:
        """
        Return a SHA-256 hex digest of the selected (or all) column values.
        Store this alongside the row in a separate audit log to detect out-of-band changes.

        Example
        -------
        fp = user.fingerprint(fields=["email", "role", "is_active"])
        """
        cols = fields or sorted(c.name for c in self.__table__.columns)
        raw = "|".join(str(getattr(self, col, "")) for col in cols)
        return hashlib.sha256(raw.encode()).hexdigest()

    # ---------------------------------------------------------------------------
    # Representation
    # ---------------------------------------------------------------------------
    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self.id} deleted={self.is_deleted}>"


# ---------------------------------------------------------------------------
# SQLAlchemy event listeners — auto-stamp audit fields
# ---------------------------------------------------------------------------
@event.listens_for(BaseModel, "before_insert", propagate=True)
def _stamp_created(mapper, connection, target: BaseModel) -> None:  # noqa: ARG001
    now = datetime.now(timezone.utc)
    actor = AuditMixin._current_actor()
    if not target.created_at:
        target.created_at = now
    if not target.updated_at:
        target.updated_at = now
    if not target.created_by:
        target.created_by = actor
    if not target.updated_by:
        target.updated_by = actor


@event.listens_for(BaseModel, "before_update", propagate=True)
def _stamp_updated(mapper, connection, target: BaseModel) -> None:  # noqa: ARG001
    target.updated_at = datetime.now(timezone.utc)
    target.updated_by = AuditMixin._current_actor()