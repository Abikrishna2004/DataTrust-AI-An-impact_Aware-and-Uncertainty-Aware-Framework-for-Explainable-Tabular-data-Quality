import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class QualityIssueBase(BaseModel):
    issue_unit: str = Field("cell", max_length=50)
    issue_type: str = Field(..., max_length=100)
    column_name: str | None = None
    row_index: int | None = None
    column_index: int | None = None
    severity: float = Field(1.0, ge=0.0)
    impact_score: float | None = None
    evidence: dict[str, Any]
    status: str = Field("detected", max_length=50)


class QualityIssueCreate(QualityIssueBase):
    quality_analysis_id: uuid.UUID
    rule_result_id: uuid.UUID | None = None


class QualityIssueRead(QualityIssueBase):
    id: uuid.UUID
    quality_analysis_id: uuid.UUID
    rule_result_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DuplicateClusterBase(BaseModel):
    cluster_label: str = Field(..., max_length=100)
    record_indices: list[int]
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    status: str = Field("unresolved", max_length=50)
    evidence: dict[str, Any] | None = None


class DuplicateClusterCreate(DuplicateClusterBase):
    quality_analysis_id: uuid.UUID


class DuplicateClusterRead(DuplicateClusterBase):
    id: uuid.UUID
    quality_analysis_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
