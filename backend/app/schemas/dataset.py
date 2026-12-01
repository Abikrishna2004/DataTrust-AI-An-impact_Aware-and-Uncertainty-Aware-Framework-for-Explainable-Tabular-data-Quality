import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class DatasetBase(BaseModel):
    name: str = Field(..., max_length=255)
    description: str | None = None
    domain: str | None = Field(None, max_length=100)
    storage_uri: str = Field(..., max_length=1024)
    format: str = Field("csv", max_length=50)
    dataset_metadata: dict[str, Any] | None = None


class DatasetCreate(DatasetBase):
    pass


class DatasetRead(DatasetBase):
    id: uuid.UUID
    owner_id: uuid.UUID | None = None
    is_deleted: bool
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DatasetColumnBase(BaseModel):
    column_name: str = Field(..., max_length=255)
    ordinal_position: int
    data_type: str = Field(..., max_length=100)
    semantic_type: str | None = Field(None, max_length=100)
    is_nullable: bool = True
    profile_summary: dict[str, Any] | None = None


class DatasetColumnCreate(DatasetColumnBase):
    dataset_version_id: uuid.UUID


class DatasetColumnRead(DatasetColumnBase):
    id: uuid.UUID
    dataset_version_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DatasetVersionBase(BaseModel):
    version_number: int = Field(..., ge=1)
    storage_uri: str = Field(..., max_length=1024)
    row_count: int = Field(0, ge=0)
    column_count: int = Field(0, ge=0)
    checksum_sha256: str = Field(..., max_length=64)
    change_summary: str | None = None


class DatasetVersionCreate(DatasetVersionBase):
    dataset_id: uuid.UUID
    parent_version_id: uuid.UUID | None = None


class DatasetVersionRead(DatasetVersionBase):
    id: uuid.UUID
    dataset_id: uuid.UUID
    parent_version_id: uuid.UUID | None = None
    is_deleted: bool
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DatasetDetailRead(DatasetRead):
    versions: list[DatasetVersionRead] = []


class DatasetVersionDetailRead(DatasetVersionRead):
    columns: list[DatasetColumnRead] = []


class DatasetUploadResponse(BaseModel):
    dataset: DatasetRead
    version: DatasetVersionRead
    columns: list[DatasetColumnRead]
    detected_encoding: str
    detected_delimiter: str

    model_config = ConfigDict(from_attributes=True)


class DatasetPreviewResponse(BaseModel):
    dataset_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    headers: list[str]
    rows: list[list[Any]]
    total_rows: int
    total_columns: int
    detected_encoding: str
    detected_delimiter: str
    formula_injections_detected: list[dict[str, Any]] = []
