import uuid
from typing import Annotated
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import decode_token
from app.db.session import get_async_db
from app.models.dataset import Dataset, DatasetVersion
from app.models.issue import QualityIssue
from app.models.quality import QualityAnalysis, QualityProfile
from app.models.repair import RepairRecommendation
from app.models.user import User

security_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security_scheme)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> User:
    """Extract and validate bearer JWT token, returning the authenticated user."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = decode_token(token)
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {err}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from err

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type: expected access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id_str: str | None = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject missing",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = uuid.UUID(user_id_str)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user ID format in token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from err

    query = select(User).where(User.id == user_id, User.is_deleted == False)  # noqa: E712
    result = await db.execute(query)
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deleted",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inactive user account",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def require_dataset_ownership(
    dataset_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> Dataset:
    """Validate that the current user owns the specified dataset."""
    query = select(Dataset).where(Dataset.id == dataset_id, Dataset.is_deleted == False)  # noqa: E712
    result = await db.execute(query)
    dataset = result.scalar_one_or_none()

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset with ID {dataset_id} not found",
        )

    if not current_user.is_superuser and dataset.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this dataset",
        )

    return dataset


async def require_analysis_ownership(
    analysis_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> QualityAnalysis:
    """Validate that the current user owns the dataset associated with this analysis."""
    query = (
        select(QualityAnalysis)
        .options(selectinload(QualityAnalysis.dataset_version).selectinload(DatasetVersion.dataset))
        .where(QualityAnalysis.id == analysis_id)
    )
    result = await db.execute(query)
    analysis = result.scalar_one_or_none()

    if analysis is None or analysis.dataset_version is None or analysis.dataset_version.dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quality analysis with ID {analysis_id} not found",
        )

    owner_id = analysis.dataset_version.dataset.owner_id
    if not current_user.is_superuser and owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this quality analysis",
        )

    return analysis


async def require_issue_ownership(
    issue_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> QualityIssue:
    """Validate that the current user owns the dataset associated with this quality issue."""
    query = (
        select(QualityIssue)
        .options(
            selectinload(QualityIssue.quality_analysis)
            .selectinload(QualityAnalysis.dataset_version)
            .selectinload(DatasetVersion.dataset)
        )
        .where(QualityIssue.id == issue_id)
    )
    result = await db.execute(query)
    issue = result.scalar_one_or_none()

    if (
        issue is None
        or issue.quality_analysis is None
        or issue.quality_analysis.dataset_version is None
        or issue.quality_analysis.dataset_version.dataset is None
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quality issue with ID {issue_id} not found",
        )

    owner_id = issue.quality_analysis.dataset_version.dataset.owner_id
    if not current_user.is_superuser and owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this quality issue",
        )

    return issue


async def require_repair_ownership(
    repair_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> RepairRecommendation:
    """Validate that the current user owns the dataset associated with this repair recommendation."""
    query = (
        select(RepairRecommendation)
        .options(
            selectinload(RepairRecommendation.quality_issue)
            .selectinload(QualityIssue.quality_analysis)
            .selectinload(QualityAnalysis.dataset_version)
            .selectinload(DatasetVersion.dataset)
        )
        .where(RepairRecommendation.id == repair_id)
    )
    result = await db.execute(query)
    rec = result.scalar_one_or_none()

    if (
        rec is None
        or rec.quality_issue is None
        or rec.quality_issue.quality_analysis is None
        or rec.quality_issue.quality_analysis.dataset_version is None
        or rec.quality_issue.quality_analysis.dataset_version.dataset is None
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repair recommendation with ID {repair_id} not found",
        )

    owner_id = rec.quality_issue.quality_analysis.dataset_version.dataset.owner_id
    if not current_user.is_superuser and owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this repair recommendation",
        )

    return rec


async def require_report_ownership(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> QualityProfile:
    """Validate that the current user owns the dataset associated with this quality report/profile."""
    query = (
        select(QualityProfile)
        .options(selectinload(QualityProfile.dataset_version).selectinload(DatasetVersion.dataset))
        .where(QualityProfile.id == report_id)
    )
    result = await db.execute(query)
    report = result.scalar_one_or_none()

    if report is None or report.dataset_version is None or report.dataset_version.dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quality report with ID {report_id} not found",
        )

    owner_id = report.dataset_version.dataset.owner_id
    if not current_user.is_superuser and owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this quality report",
        )

    return report
