import uuid
from datetime import datetime
from typing import Any, TYPE_CHECKING
from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, JSONBType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType

if TYPE_CHECKING:
    from app.models.dataset import DatasetVersion
    from app.models.issue import QualityIssue
    from app.models.quality import QualityAnalysis


class RepairRecommendation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 10: repair_recommendations - Candidate repairs from whitelisted functions."""

    __tablename__ = "repair_recommendations"
    __table_args__ = (
        Index("ix_repair_recommendations_issue_status", "quality_issue_id", "status"),
    )

    quality_issue_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("quality_issues.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    whitelisted_function: Mapped[str] = mapped_column(String(255), nullable=False)
    candidate_value: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    abstention_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="proposed", index=True)

    # Relationships
    quality_issue: Mapped["QualityIssue"] = relationship(
        "QualityIssue",
        back_populates="recommendations",
    )
    approvals: Mapped[list["RepairApproval"]] = relationship(
        "RepairApproval",
        back_populates="recommendation",
        cascade="all, delete-orphan",
    )
    executions: Mapped[list["RepairExecution"]] = relationship(
        "RepairExecution",
        back_populates="recommendation",
    )


class RepairBatch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 11: repair_batches - Grouping of repairs scheduled for execution."""

    __tablename__ = "repair_batches"

    quality_analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("quality_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)

    # Relationships
    quality_analysis: Mapped["QualityAnalysis"] = relationship(
        "QualityAnalysis",
        back_populates="repair_batches",
    )
    executions: Mapped[list["RepairExecution"]] = relationship(
        "RepairExecution",
        back_populates="repair_batch",
        cascade="all, delete-orphan",
    )


class RepairExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 12: repair_executions - Execution of approved repair producing new dataset version."""

    __tablename__ = "repair_executions"

    repair_batch_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("repair_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("repair_recommendations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    target_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    execution_log: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # Relationships
    repair_batch: Mapped["RepairBatch"] = relationship(
        "RepairBatch",
        back_populates="executions",
    )
    recommendation: Mapped["RepairRecommendation"] = relationship(
        "RepairRecommendation",
        back_populates="executions",
    )
    target_version: Mapped["DatasetVersion | None"] = relationship(
        "DatasetVersion",
        back_populates="originating_repairs",
        foreign_keys=[target_version_id],
    )
    cell_modifications: Mapped[list["RepairCellModification"]] = relationship(
        "RepairCellModification",
        back_populates="repair_execution",
        cascade="all, delete-orphan",
    )
    approvals: Mapped[list["RepairApproval"]] = relationship(
        "RepairApproval",
        back_populates="repair_execution",
    )


class RepairCellModification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 13: repair_cell_modifications - Original vs repaired value audit."""

    __tablename__ = "repair_cell_modifications"

    repair_execution_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("repair_executions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    column_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_value: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    repaired_value: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)

    # Relationship
    repair_execution: Mapped["RepairExecution"] = relationship(
        "RepairExecution",
        back_populates="cell_modifications",
    )


class RepairApproval(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 14: repair_approvals - Human approval records and rationale."""

    __tablename__ = "repair_approvals"

    recommendation_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("repair_recommendations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repair_execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("repair_executions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    approver: Mapped[str] = mapped_column(String(255), nullable=False)
    decision: Mapped[str] = mapped_column(String(50), nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(nullable=False)

    # Relationships
    recommendation: Mapped["RepairRecommendation"] = relationship(
        "RepairRecommendation",
        back_populates="approvals",
    )
    repair_execution: Mapped["RepairExecution | None"] = relationship(
        "RepairExecution",
        back_populates="approvals",
    )
