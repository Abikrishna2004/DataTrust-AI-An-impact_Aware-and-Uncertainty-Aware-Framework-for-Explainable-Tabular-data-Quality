import uuid
from datetime import datetime
from typing import Any
from sqlalchemy import Boolean, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB, UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import JSON, TypeDecorator, Uuid

# Portable JSONB type that falls back to JSON on SQLite
JSONBType = PG_JSONB().with_variant(JSON(), "sqlite")

# Portable UUID type
UUIDType = PG_UUID(as_uuid=True).with_variant(Uuid(as_uuid=True), "sqlite")


class Base(DeclarativeBase):
    """Base declarative class for all Data Trust SQLAlchemy models."""
    pass


class TimestampMixin:
    """Mixin adding created_at and updated_at with UTC server defaults."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SoftDeleteMixin:
    """Mixin supporting soft-delete semantics for retention-critical tables."""

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        index=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )


class UUIDPrimaryKeyMixin:
    """Mixin providing UUID primary keys with automatic uuid4 generation."""

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )
