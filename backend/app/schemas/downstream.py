import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class DownstreamModelBase(BaseModel):
    name: str = Field(..., max_length=255)
    task_type: str = Field(..., max_length=50)
    target_column: str | None = None
    evaluation_metric: str = Field("f1", max_length=50)
    feature_weights: dict[str, Any] | None = None
    model_parameters: dict[str, Any] | None = Field(default=None, alias="model_config")

    model_config = ConfigDict(populate_by_name=True, protected_namespaces=())


class DownstreamModelCreate(DownstreamModelBase):
    pass


class DownstreamModelRead(DownstreamModelBase):
    id: uuid.UUID
    is_deleted: bool
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True, protected_namespaces=())


class AuditLogBase(BaseModel):
    entity_type: str = Field(..., max_length=100)
    entity_id: uuid.UUID
    action: str = Field(..., max_length=100)
    actor: str = Field(..., max_length=255)
    details: dict[str, Any] | None = None
    checksum: str | None = Field(None, max_length=64)


class AuditLogCreate(AuditLogBase):
    pass


class AuditLogRead(AuditLogBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
