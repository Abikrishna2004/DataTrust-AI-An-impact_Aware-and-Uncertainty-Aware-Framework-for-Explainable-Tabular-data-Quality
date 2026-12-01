import uuid
from typing import Any, TYPE_CHECKING
from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, JSONBType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType

if TYPE_CHECKING:
    from app.models.quality import AnalysisRuleResult, QualityAnalysis
    from app.models.repair import RepairRecommendation


class QualityIssue(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 8: quality_issues - Specific detected issue instance."""

    __tablename__ = "quality_issues"
    __table_args__ = (
        Index("ix_quality_issues_analysis_status", "quality_analysis_id", "status"),
        Index("ix_quality_issues_analysis_impact", "quality_analysis_id", "impact_score"),
    )

    quality_analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("quality_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_result_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("analysis_rule_results.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    issue_unit: Mapped[str] = mapped_column(String(50), nullable=False, default="cell")
    issue_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    column_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    row_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    severity: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    impact_score: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="detected", index=True)

    # Relationships
    quality_analysis: Mapped["QualityAnalysis"] = relationship(
        "QualityAnalysis",
        back_populates="issues",
    )
    rule_result: Mapped["AnalysisRuleResult | None"] = relationship(
        "AnalysisRuleResult",
        back_populates="issues",
    )
    recommendations: Mapped[list["RepairRecommendation"]] = relationship(
        "RepairRecommendation",
        back_populates="quality_issue",
        cascade="all, delete-orphan",
    )


class DuplicateCluster(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Table 9: duplicate_clusters - Groupings of fuzzy-matched records."""

    __tablename__ = "duplicate_clusters"

    quality_analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("quality_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cluster_label: Mapped[str] = mapped_column(String(100), nullable=False)
    record_indices: Mapped[list[int]] = mapped_column(JSONBType, nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="unresolved")
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)

    # Relationship
    quality_analysis: Mapped["QualityAnalysis"] = relationship(
        "QualityAnalysis",
        back_populates="duplicate_clusters",
    )
