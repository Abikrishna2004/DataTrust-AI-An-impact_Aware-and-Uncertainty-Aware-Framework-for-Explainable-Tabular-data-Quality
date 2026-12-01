import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class RepairRecommendationBase(BaseModel):
    whitelisted_function: str = Field(..., max_length=255)
    candidate_value: dict[str, Any]
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    abstention_flag: bool = False
    explanation: str | None = None
    status: str = Field("proposed", max_length=50)


class RepairRecommendationCreate(RepairRecommendationBase):
    quality_issue_id: uuid.UUID


class RepairRecommendationRead(RepairRecommendationBase):
    id: uuid.UUID
    quality_issue_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RepairBatchCreate(BaseModel):
    quality_analysis_id: uuid.UUID
    name: str = Field(..., max_length=255)
    status: str = Field("pending", max_length=50)
    summary: dict[str, Any] | None = None


class RepairBatchRead(RepairBatchCreate):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RepairExecutionCreate(BaseModel):
    repair_batch_id: uuid.UUID
    recommendation_id: uuid.UUID
    target_version_id: uuid.UUID | None = None
    status: str = Field("pending", max_length=50)
    execution_log: dict[str, Any] | None = None


class RepairExecutionRead(RepairExecutionCreate):
    id: uuid.UUID
    executed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RepairCellModificationCreate(BaseModel):
    repair_execution_id: uuid.UUID
    row_index: int
    column_name: str = Field(..., max_length=255)
    original_value: dict[str, Any] | None = None
    repaired_value: dict[str, Any] | None = None


class RepairCellModificationRead(RepairCellModificationCreate):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RepairApprovalCreate(BaseModel):
    recommendation_id: uuid.UUID
    repair_execution_id: uuid.UUID | None = None
    approver: str = Field(..., max_length=255)
    decision: str = Field(..., max_length=50)
    rationale: str | None = None
    evidence_snapshot: dict[str, Any] | None = None
    decided_at: datetime


class RepairApprovalRead(RepairApprovalCreate):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
