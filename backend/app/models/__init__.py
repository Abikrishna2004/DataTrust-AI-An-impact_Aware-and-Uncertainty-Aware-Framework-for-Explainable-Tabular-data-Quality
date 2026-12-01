"""Data Trust model registry exposing all tables."""

from app.models.base import Base, JSONBType, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType
from app.models.dataset import Dataset, DatasetColumn, DatasetVersion
from app.models.downstream import AuditLog, DownstreamModel
from app.models.issue import DuplicateCluster, QualityIssue
from app.models.quality import AnalysisRuleResult, QualityAnalysis, QualityProfile, QualityRule
from app.models.repair import (
    RepairApproval,
    RepairBatch,
    RepairCellModification,
    RepairExecution,
    RepairRecommendation,
)
from app.models.user import User

__all__ = [
    "Base",
    "UUIDPrimaryKeyMixin",
    "TimestampMixin",
    "SoftDeleteMixin",
    "JSONBType",
    "UUIDType",
    # User / Auth
    "User",
    # Tables 1-3
    "Dataset",
    "DatasetVersion",
    "DatasetColumn",
    # Tables 4-7
    "QualityRule",
    "QualityProfile",
    "QualityAnalysis",
    "AnalysisRuleResult",
    # Tables 8-9
    "QualityIssue",
    "DuplicateCluster",
    # Tables 10-14
    "RepairRecommendation",
    "RepairBatch",
    "RepairExecution",
    "RepairCellModification",
    "RepairApproval",
    # Tables 15-16
    "DownstreamModel",
    "AuditLog",
]
