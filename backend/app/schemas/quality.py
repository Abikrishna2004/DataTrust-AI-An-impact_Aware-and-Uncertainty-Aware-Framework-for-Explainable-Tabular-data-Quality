import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class QualityRuleBase(BaseModel):
    name: str = Field(..., max_length=255)
    rule_type: str = Field(..., max_length=100)
    dimension: str = Field(..., max_length=50)
    severity: float = Field(1.0, ge=0.0)
    description: str | None = None
    parameters: dict[str, Any] | None = None
    is_active: bool = True


class QualityRuleCreate(QualityRuleBase):
    pass


class QualityRuleRead(QualityRuleBase):
    id: uuid.UUID
    is_deleted: bool
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QualityProfileCreate(BaseModel):
    dataset_version_id: uuid.UUID
    profile_data: dict[str, Any]
    summary_stats: dict[str, Any] | None = None
    generated_at: datetime


class QualityProfileRead(QualityProfileCreate):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QualityAnalysisCreate(BaseModel):
    dataset_version_id: uuid.UUID
    config: dict[str, Any] | None = None


class QualityAnalysisRead(BaseModel):
    id: uuid.UUID
    dataset_version_id: uuid.UUID
    status: str
    trust_score: float | None = None
    score_breakdown: dict[str, Any] | None = None
    config: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AnalysisRuleResultCreate(BaseModel):
    quality_analysis_id: uuid.UUID
    quality_rule_id: uuid.UUID | None = None
    status: str
    violation_count: int = 0
    metric_value: float | None = None
    execution_time_ms: float | None = None
    details: dict[str, Any] | None = None


class AnalysisRuleResultRead(AnalysisRuleResultCreate):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
