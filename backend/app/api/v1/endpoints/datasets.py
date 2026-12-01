import uuid
from typing import Annotated, Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_dataset_ownership
from app.db.session import get_async_db
from app.models.dataset import Dataset, DatasetColumn, DatasetVersion
from app.models.user import User
from app.schemas.dataset import (
    DatasetColumnRead,
    DatasetDetailRead,
    DatasetPreviewResponse,
    DatasetRead,
    DatasetUploadResponse,
    DatasetVersionRead,
)
from app.services.ingestion import ingest_dataset_file, parse_tabular_data
from app.storage import get_storage_backend
from app.storage.base import StorageBackend
from app.utils.file_validation import (
    check_formula_injections,
    detect_magic_bytes,
    sanitize_filename,
    sanitize_formula_value,
)

router = APIRouter()


@router.post(
    "/upload",
    response_model=DatasetUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest a new dataset",
)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str | None = Form(None),
    description: str | None = Form(None),
    domain: str | None = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    storage: StorageBackend = Depends(get_storage_backend),
) -> DatasetUploadResponse:
    """
    Ingest a new dataset:
    - Validates magic bytes, file size, safe archive/macro checks
    - Detects encoding, delimiters, headers, and column types
    - Stores raw bytes immutably under StorageBackend
    - Creates initial DatasetVersion (v1) and DatasetColumn definitions
    """
    content = await file.read()
    original_filename = file.filename or "uploaded_data.csv"

    dataset, version, columns, encoding, delimiter, _ = await ingest_dataset_file(
        db=db,
        storage=storage,
        content=content,
        original_filename=original_filename,
        user_id=current_user.id,
        name=name,
        description=description,
        domain=domain,
    )

    return DatasetUploadResponse(
        dataset=DatasetRead.model_validate(dataset),
        version=DatasetVersionRead.model_validate(version),
        columns=[DatasetColumnRead.model_validate(col) for col in columns],
        detected_encoding=encoding,
        detected_delimiter=delimiter,
    )


@router.get(
    "",
    response_model=list[DatasetRead],
    summary="List datasets accessible to current user",
)
async def list_datasets(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search: str | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> list[DatasetRead]:
    """Retrieve datasets owned by current user with optional title search and pagination."""
    query = select(Dataset).where(Dataset.is_deleted == False)  # noqa: E712

    if not current_user.is_superuser:
        query = query.where(Dataset.owner_id == current_user.id)

    if search:
        query = query.where(Dataset.name.ilike(f"%{search}%"))

    query = query.order_by(Dataset.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    datasets = result.scalars().all()

    return [DatasetRead.model_validate(d) for d in datasets]


@router.get(
    "/{dataset_id}",
    response_model=DatasetDetailRead,
    summary="Get dataset details and version history",
)
async def get_dataset(
    dataset: Annotated[Dataset, Depends(require_dataset_ownership)],
    db: AsyncSession = Depends(get_async_db),
) -> DatasetDetailRead:
    """Retrieve dataset details including its version lineage."""
    query = (
        select(Dataset)
        .options(selectinload(Dataset.versions))
        .where(Dataset.id == dataset.id)
    )
    result = await db.execute(query)
    full_dataset = result.scalar_one()

    # Sort versions descending
    sorted_versions = sorted(full_dataset.versions, key=lambda v: v.version_number, reverse=True)

    detail = DatasetDetailRead.model_validate(full_dataset)
    detail.versions = [DatasetVersionRead.model_validate(v) for v in sorted_versions]
    return detail


@router.get(
    "/{dataset_id}/preview",
    response_model=DatasetPreviewResponse,
    summary="Preview dataset tabular data",
)
async def preview_dataset(
    dataset: Annotated[Dataset, Depends(require_dataset_ownership)],
    version_number: int | None = Query(None, description="Specific version to preview (defaults to latest)"),
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_async_db),
    storage: StorageBackend = Depends(get_storage_backend),
) -> DatasetPreviewResponse:
    """
    Fetch preview rows for a dataset version:
    - Retrieves raw data from StorageBackend
    - Sanitizes formulas for display to prevent spreadsheet formula injection
    - Reports detected formula injection cells
    """
    if version_number is not None:
        v_query = select(DatasetVersion).where(
            DatasetVersion.dataset_id == dataset.id,
            DatasetVersion.version_number == version_number,
        )
    else:
        v_query = (
            select(DatasetVersion)
            .where(DatasetVersion.dataset_id == dataset.id)
            .order_by(DatasetVersion.version_number.desc())
        )

    v_result = await db.execute(v_query)
    version = v_result.scalars().first()

    if not version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Specified dataset version not found",
        )

    # Read from storage
    raw_content = await storage.get_file(version.storage_uri)
    filename = sanitize_filename(version.storage_uri.split("/")[-1])
    detected_type = detect_magic_bytes(raw_content)

    df, encoding, delimiter = parse_tabular_data(raw_content, filename, detected_type)

    headers = [str(col) for col in df.columns]
    preview_df = df.head(limit)
    raw_rows = preview_df.values.tolist()

    detected_injections = check_formula_injections(raw_rows)

    # Sanitize rows for safe browser/spreadsheet presentation
    sanitized_rows: list[list[Any]] = [
        [sanitize_formula_value(cell) for cell in row]
        for row in raw_rows
    ]

    return DatasetPreviewResponse(
        dataset_id=dataset.id,
        version_id=version.id,
        version_number=version.version_number,
        headers=headers,
        rows=sanitized_rows,
        total_rows=len(df),
        total_columns=len(df.columns),
        detected_encoding=encoding,
        detected_delimiter=delimiter,
        formula_injections_detected=detected_injections,
    )


@router.post(
    "/{dataset_id}/versions",
    response_model=DatasetUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new version for an existing dataset",
)
async def create_dataset_version(
    dataset: Annotated[Dataset, Depends(require_dataset_ownership)],
    file: UploadFile = File(...),
    change_summary: str | None = Form(None),
    db: AsyncSession = Depends(get_async_db),
    storage: StorageBackend = Depends(get_storage_backend),
) -> DatasetUploadResponse:
    """
    Upload a new version to an existing dataset:
    - Stores as an immutable child version linked to the prior version
    - Increments version number
    - Re-evaluates schema and columns
    """
    content = await file.read()
    original_filename = file.filename or f"version_update.csv"

    updated_dataset, version, columns, encoding, delimiter, _ = await ingest_dataset_file(
        db=db,
        storage=storage,
        content=content,
        original_filename=original_filename,
        user_id=dataset.owner_id or uuid.uuid4(),
        dataset_id=dataset.id,
        change_summary=change_summary,
    )

    return DatasetUploadResponse(
        dataset=DatasetRead.model_validate(updated_dataset),
        version=DatasetVersionRead.model_validate(version),
        columns=[DatasetColumnRead.model_validate(col) for col in columns],
        detected_encoding=encoding,
        detected_delimiter=delimiter,
    )
