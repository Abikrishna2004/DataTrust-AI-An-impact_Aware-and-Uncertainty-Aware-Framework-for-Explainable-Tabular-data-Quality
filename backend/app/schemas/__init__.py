"""Pydantic v2 schemas for all Data Trust resources."""

from app.schemas.dataset import (
    DatasetColumnCreate,
    DatasetColumnRead,
    DatasetCreate,
    DatasetRead,
    DatasetVersionCreate,
    DatasetVersionRead,
)
from app.schemas.downstream import (
    AuditLogCreate,
    AuditLogRead,
    DownstreamModelCreate,
    DownstreamModelRead,
)
from app.schemas.health import HealthResponse
from app.schemas.issue import (
    DuplicateClusterCreate,
    DuplicateClusterRead,
    QualityIssueCreate,
    QualityIssueRead,
)
from app.schemas.quality import (
    AnalysisRuleResultCreate,
    AnalysisRuleResultRead,
    QualityAnalysisCreate,
    QualityAnalysisRead,
    QualityProfileCreate,
    QualityProfileRead,
    QualityRuleCreate,
    QualityRuleRead,
)
from app.schemas.repair import (
    RepairApprovalCreate,
    RepairApprovalRead,
    RepairBatchCreate,
    RepairBatchRead,
    RepairCellModificationCreate,
    RepairCellModificationRead,
    RepairExecutionCreate,
    RepairExecutionRead,
    RepairRecommendationCreate,
    RepairRecommendationRead,
)

__all__ = [
    "HealthResponse",
    # Datasets
    "DatasetCreate",
    "DatasetRead",
    "DatasetVersionCreate",
    "DatasetVersionRead",
    "DatasetColumnCreate",
    "DatasetColumnRead",
    # Quality
    "QualityRuleCreate",
    "QualityRuleRead",
    "QualityProfileCreate",
    "QualityProfileRead",
    "QualityAnalysisCreate",
    "QualityAnalysisRead",
    "AnalysisRuleResultCreate",
    "AnalysisRuleResultRead",
    # Issues
    "QualityIssueCreate",
    "QualityIssueRead",
    "DuplicateClusterCreate",
    "DuplicateClusterRead",
    # Repairs
    "RepairRecommendationCreate",
    "RepairRecommendationRead",
    "RepairBatchCreate",
    "RepairBatchRead",
    "RepairExecutionCreate",
    "RepairExecutionRead",
    "RepairCellModificationCreate",
    "RepairCellModificationRead",
    "RepairApprovalCreate",
    "RepairApprovalRead",
    # Downstream & Audit
    "DownstreamModelCreate",
    "DownstreamModelRead",
    "AuditLogCreate",
    "AuditLogRead",
]
