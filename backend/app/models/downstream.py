import uuid
from typing import Any
from sqlalchemy import Float, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, JSONBType, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class DownstreamModel(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Table 15: downstream_models - Task definitions for impact prioritization."""

    __tablename__ = "downstream_models"

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    task_type: Mapped[str] = mapped_column(String(50), nullable=False)  # classification, regression, analytics
    target_column: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evaluation_metric: Mapped[str] = mapped_column(String(50), nullable=False, default="f1")
    feature_weights: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    model_config: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)


class AuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 16: audit_logs - Full provenance and audit trail for data mutations."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_action", "action"),
    )

    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUIDType, nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    actor: Mapped[str] = mapped_column(String(255), nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
