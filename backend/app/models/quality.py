import uuid
from datetime import datetime
from typing import Any, TYPE_CHECKING
from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, JSONBType, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType

if TYPE_CHECKING:
    from app.models.dataset import DatasetVersion
    from app.models.issue import DuplicateCluster, QualityIssue
    from app.models.repair import RepairBatch


class QualityRule(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Table 4: quality_rules - Frozen registry of verification rules."""

    __tablename__ = "quality_rules"

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    rule_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    dimension: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    severity: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parameters: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    rule_results: Mapped[list["AnalysisRuleResult"]] = relationship(
        "AnalysisRuleResult",
        back_populates="rule",
    )


class QualityProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 5: quality_profiles - Statistical distributions & summary stats."""

    __tablename__ = "quality_profiles"

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    profile_data: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    summary_stats: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    generated_at: Mapped[datetime] = mapped_column(nullable=False)

    # Relationships
    dataset_version: Mapped["DatasetVersion"] = relationship(
        "DatasetVersion",
        back_populates="profiles",
    )


class QualityAnalysis(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 6: quality_analyses - Execution run of data verification."""

    __tablename__ = "quality_analyses"
    __table_args__ = (
        Index("ix_quality_analyses_version_status", "dataset_version_id", "status"),
    )

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("dataset_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    trust_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    score_breakdown: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    config: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # Relationships
    dataset_version: Mapped["DatasetVersion"] = relationship(
        "DatasetVersion",
        back_populates="analyses",
    )
    rule_results: Mapped[list["AnalysisRuleResult"]] = relationship(
        "AnalysisRuleResult",
        back_populates="quality_analysis",
        cascade="all, delete-orphan",
    )
    issues: Mapped[list["QualityIssue"]] = relationship(
        "QualityIssue",
        back_populates="quality_analysis",
        cascade="all, delete-orphan",
    )
    duplicate_clusters: Mapped[list["DuplicateCluster"]] = relationship(
        "DuplicateCluster",
        back_populates="quality_analysis",
        cascade="all, delete-orphan",
    )
    repair_batches: Mapped[list["RepairBatch"]] = relationship(
        "RepairBatch",
        back_populates="quality_analysis",
        cascade="all, delete-orphan",
    )


class AnalysisRuleResult(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 7: analysis_rule_results - Per-rule evaluation outputs."""

    __tablename__ = "analysis_rule_results"

    quality_analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("quality_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quality_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("quality_rules.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    violation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    execution_time_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)

    # Relationships
    quality_analysis: Mapped["QualityAnalysis"] = relationship(
        "QualityAnalysis",
        back_populates="rule_results",
    )
    rule: Mapped["QualityRule | None"] = relationship(
        "QualityRule",
        back_populates="rule_results",
    )
    issues: Mapped[list["QualityIssue"]] = relationship(
        "QualityIssue",
        back_populates="rule_result",
    )
