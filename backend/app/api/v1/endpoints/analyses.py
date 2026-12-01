"""Analyses API endpoints for Modules 2, 3, 4, and 5:
- POST /analyses: Create an analysis for a dataset version
- GET /analyses/{id}: Get analysis execution status and trust score
- POST /analyses/{id}/profile: Run profiling and persist quality profile
- GET /analyses/{id}/profile: Fetch quality profile
- POST /analyses/{id}/detect: Run multi-detector quality assessment and persist issues
- GET /analyses/{id}/issues: Fetch detected quality issues with filtering & pagination
- POST /analyses/{id}/impact: Simulate counterfactual downstream impact on a copy
- POST /analyses/{id}/prioritize: Compute priority ranking with configurable weights and correction risk
- GET /analyses/{id}/priorities: Retrieve prioritized issues
- POST /analyses/{id}/recommendations: Batch generate uncertainty-calibrated recommendations
"""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import (
    get_current_user,
    require_analysis_ownership,
)
from app.db.session import get_async_db
from app.models.dataset import DatasetVersion
from app.models.issue import QualityIssue
from app.models.quality import QualityAnalysis, QualityProfile
from app.models.repair import RepairRecommendation
from app.models.user import User
from app.schemas.issue import QualityIssueRead
from app.schemas.quality import (
    QualityAnalysisCreate,
    QualityAnalysisRead,
    QualityProfileRead,
)
from app.schemas.repair import RepairRecommendationRead
from app.services.detection import execute_and_persist_detection
from app.services.impact_analysis import simulate_counterfactual_impact
from app.services.ingestion import parse_tabular_data
from app.services.prioritization import compute_prioritization
from app.services.profiling import compute_dataset_profile
from app.services.uncertainty import generate_candidate_recommendations
from app.storage import get_storage_backend
from app.storage.base import StorageBackend
from app.utils.file_validation import detect_magic_bytes, sanitize_filename

router = APIRouter()


class ImpactRequest(BaseModel):
    target_column: str
    metric_name: str = "sum"
    ml_feature_columns: list[str] | None = None


class PrioritizeRequest(BaseModel):
    target_column: str | None = None
    metric_name: str | None = None
    weights: dict[str, float] | None = None


async def _load_dataframe_from_version(
    version: DatasetVersion,
    storage: StorageBackend
) -> pd.DataFrame:
    """Helper to load a DataFrame from stored dataset version file."""
    raw_content = await storage.get_file(version.storage_uri)
    filename = sanitize_filename(version.storage_uri.split("/")[-1])
    detected_type = detect_magic_bytes(raw_content)
    df, _, _ = parse_tabular_data(raw_content, filename, detected_type)
    return df


@router.post(
    "",
    response_model=QualityAnalysisRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new quality analysis run",
)
async def create_analysis(
    payload: QualityAnalysisCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> QualityAnalysis:
    """Create a new quality analysis for a dataset version owned by current user."""
    # Verify dataset version and ownership
    query = (
        select(DatasetVersion)
        .options(selectinload(DatasetVersion.dataset))
        .where(DatasetVersion.id == payload.dataset_version_id)
    )
    res = await db.execute(query)
    version = res.scalar_one_or_none()

    if not version or not version.dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset version {payload.dataset_version_id} not found",
        )

    if not current_user.is_superuser and version.dataset.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to analyze this dataset",
        )

    analysis = QualityAnalysis(
        dataset_version_id=payload.dataset_version_id,
        config=payload.config or {},
        status="pending",
    )
    db.add(analysis)
    await db.commit()
    await db.refresh(analysis)
    return analysis


@router.get(
    "/{analysis_id}",
    response_model=QualityAnalysisRead,
    summary="Get quality analysis status and trust score",
)
async def get_analysis(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
) -> QualityAnalysis:
    """Retrieve analysis record and trust score."""
    return analysis


@router.post(
    "/{analysis_id}/profile",
    response_model=QualityProfileRead,
    summary="Run dataset profiling for this analysis",
)
async def profile_analysis_dataset(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    storage: Annotated[StorageBackend, Depends(get_storage_backend)],
) -> QualityProfile:
    """Compute statistical distributions, moments, correlation matrices, and missingness association.
    
    Persists results in quality_profiles.
    """
    version = analysis.dataset_version
    if not version:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Analysis has no associated dataset version",
        )

    df = await _load_dataframe_from_version(version, storage)
    profile_results = compute_dataset_profile(df)

    summary = {
        "row_count": profile_results["row_count"],
        "column_count": profile_results["column_count"],
        "total_cells": profile_results["total_cells"],
        "missing_cells": profile_results["missing_analysis"]["total_missing_cells"],
        "missing_percentage": profile_results["missing_analysis"]["overall_missing_percentage"],
        "duplicate_rows": profile_results["duplicate_profile"]["exact_duplicate_rows"],
        "sampling_method": profile_results["metadata"]["sampling_method"],
    }

    # Check if a profile already exists for this version
    p_query = select(QualityProfile).where(QualityProfile.dataset_version_id == version.id)
    p_res = await db.execute(p_query)
    existing_profile = p_res.scalar_one_or_none()

    if existing_profile:
        existing_profile.profile_data = profile_results
        existing_profile.summary_stats = summary
        existing_profile.generated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(existing_profile)
        return existing_profile

    new_profile = QualityProfile(
        dataset_version_id=version.id,
        profile_data=profile_results,
        summary_stats=summary,
        generated_at=datetime.utcnow(),
    )
    db.add(new_profile)
    await db.commit()
    await db.refresh(new_profile)
    return new_profile


@router.get(
    "/{analysis_id}/profile",
    response_model=QualityProfileRead,
    summary="Get existing quality profile for analysis",
)
async def get_analysis_profile(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> QualityProfile:
    """Retrieve previously computed dataset profile."""
    version = analysis.dataset_version
    p_query = select(QualityProfile).where(QualityProfile.dataset_version_id == version.id)
    p_res = await db.execute(p_query)
    profile = p_res.scalar_one_or_none()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not generated yet. Trigger generation via POST /analyses/{id}/profile",
        )
    return profile


@router.post(
    "/{analysis_id}/detect",
    response_model=QualityAnalysisRead,
    summary="Run multi-detector quality issue identification",
)
async def run_analysis_detection(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    storage: Annotated[StorageBackend, Depends(get_storage_backend)],
) -> QualityAnalysis:
    """Execute all frozen detectors and persist quality issues, duplicate clusters, and rule summaries."""
    version = analysis.dataset_version
    if not version:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Analysis has no associated dataset version",
        )

    df = await _load_dataframe_from_version(version, storage)
    updated_analysis = await execute_and_persist_detection(
        quality_analysis_id=analysis.id,
        df=df,
        db=db,
        config=analysis.config,
    )
    return updated_analysis


@router.get(
    "/{analysis_id}/issues",
    response_model=list[QualityIssueRead],
    summary="Get detected quality issues with filtering & pagination",
)
async def list_analysis_issues(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    issue_type: str | None = Query(None, description="Filter by issue type"),
    min_severity: float | None = Query(None, ge=0.0, le=1.0, description="Minimum issue severity"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Annotated[AsyncSession, Depends(get_async_db)] = None,
) -> list[QualityIssue]:
    """Retrieve paginated quality issues for an analysis."""
    stmt = select(QualityIssue).where(QualityIssue.quality_analysis_id == analysis.id)

    if issue_type:
        stmt = stmt.where(QualityIssue.issue_type == issue_type)
    if min_severity is not None:
        stmt = stmt.where(QualityIssue.severity >= min_severity)

    stmt = stmt.order_by(QualityIssue.impact_score.desc().nullslast()).offset(skip).limit(limit)
    res = await db.execute(stmt)
    return list(res.scalars().all())


@router.post(
    "/{analysis_id}/impact",
    summary="Compute downstream counterfactual impact of issues on a copy",
)
async def compute_analysis_impact(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    payload: ImpactRequest,
    db: Annotated[AsyncSession, Depends(get_async_db)],
    storage: Annotated[StorageBackend, Depends(get_storage_backend)],
) -> list[dict[str, Any]]:
    """Simulate counterfactual downstream impact for all detected issues on an isolated dataset copy."""
    version = analysis.dataset_version
    if not version:
        raise HTTPException(status_code=400, detail="Analysis has no associated dataset version")

    df = await _load_dataframe_from_version(version, storage)

    # Fetch issues
    stmt = select(QualityIssue).where(QualityIssue.quality_analysis_id == analysis.id)
    res = await db.execute(stmt)
    db_issues = list(res.scalars().all())

    issues_data = [
        {
            "id": str(iss.id),
            "issue_unit": iss.issue_unit,
            "issue_type": iss.issue_type,
            "column_name": iss.column_name,
            "row_index": iss.row_index,
            "severity": iss.severity,
            "evidence": iss.evidence,
        }
        for iss in db_issues
    ]

    impact_results = simulate_counterfactual_impact(
        df=df,
        issues=issues_data,
        target_column=payload.target_column,
        metric_name=payload.metric_name,
        ml_feature_columns=payload.ml_feature_columns,
    )

    # Update issue impact scores in DB
    impact_map = {res["issue_id"]: res["relative_impact"] for res in impact_results if res.get("issue_id")}
    for iss in db_issues:
        if str(iss.id) in impact_map:
            iss.impact_score = impact_map[str(iss.id)]
    await db.commit()

    return impact_results


@router.post(
    "/{analysis_id}/prioritize",
    summary="Compute prioritized issue rankings with configurable weights and correction risk",
)
async def prioritize_analysis_issues(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    payload: PrioritizeRequest | None = None,
    db: Annotated[AsyncSession, Depends(get_async_db)] = None,
    storage: Annotated[StorageBackend, Depends(get_storage_backend)] = None,
) -> list[dict[str, Any]]:
    """Prioritize detected issues using: Priority = 0.50*Impact + 0.30*Severity + 0.20*Confidence."""
    req = payload or PrioritizeRequest()
    version = analysis.dataset_version

    stmt = select(QualityIssue).where(QualityIssue.quality_analysis_id == analysis.id)
    res = await db.execute(stmt)
    db_issues = list(res.scalars().all())
    if not db_issues:
        return []

    # If target column specified for on-the-fly impact calculation
    impact_map: dict[str, float] = {}
    if req.target_column and storage and version:
        df = await _load_dataframe_from_version(version, storage)
        issues_data = [
            {
                "id": str(iss.id),
                "issue_unit": iss.issue_unit,
                "issue_type": iss.issue_type,
                "column_name": iss.column_name,
                "row_index": iss.row_index,
                "severity": iss.severity,
                "evidence": iss.evidence,
            }
            for iss in db_issues
        ]
        impact_results = simulate_counterfactual_impact(
            df=df,
            issues=issues_data,
            target_column=req.target_column,
            metric_name=req.metric_name or "sum",
        )
        impact_map = {res["issue_id"]: res["relative_impact"] for res in impact_results if res.get("issue_id")}
        for iss in db_issues:
            if str(iss.id) in impact_map:
                iss.impact_score = impact_map[str(iss.id)]
        await db.commit()

    issues_for_prioritization = [
        {
            "id": str(iss.id),
            "issue_unit": iss.issue_unit,
            "issue_type": iss.issue_type,
            "column_name": iss.column_name,
            "row_index": iss.row_index,
            "severity": iss.severity,
            "impact_score": iss.impact_score or 0.0,
            "evidence": iss.evidence,
        }
        for iss in db_issues
    ]

    prioritized = compute_prioritization(
        issues=issues_for_prioritization,
        impact_scores=impact_map if impact_map else None,
        weights=req.weights,
    )
    return prioritized


@router.get(
    "/{analysis_id}/priorities",
    summary="Get current prioritized issues list",
)
async def get_analysis_priorities(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> list[dict[str, Any]]:
    """Retrieve prioritized issues ordered by calculated priority and impact score."""
    stmt = (
        select(QualityIssue)
        .where(QualityIssue.quality_analysis_id == analysis.id)
        .order_by(QualityIssue.impact_score.desc().nullslast())
    )
    res = await db.execute(stmt)
    db_issues = list(res.scalars().all())

    issues_data = [
        {
            "id": str(iss.id),
            "issue_unit": iss.issue_unit,
            "issue_type": iss.issue_type,
            "column_name": iss.column_name,
            "row_index": iss.row_index,
            "severity": iss.severity,
            "impact_score": iss.impact_score or 0.0,
            "evidence": iss.evidence,
        }
        for iss in db_issues
    ]

    return compute_prioritization(issues_data)


@router.post(
    "/{analysis_id}/recommendations",
    response_model=list[RepairRecommendationRead],
    summary="Batch generate calibrated recommendations for all issues",
)
async def generate_analysis_recommendations(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    storage: Annotated[StorageBackend, Depends(get_storage_backend)],
) -> list[RepairRecommendation]:
    """Batch generate whitelisted recommendations for all detected issues in analysis."""
    version = analysis.dataset_version
    df = await _load_dataframe_from_version(version, storage)

    stmt = select(QualityIssue).where(QualityIssue.quality_analysis_id == analysis.id)
    res = await db.execute(stmt)
    issues = list(res.scalars().all())

    all_created: list[RepairRecommendation] = []
    for iss in issues:
        iss_dict = {
            "id": iss.id,
            "issue_unit": iss.issue_unit,
            "issue_type": iss.issue_type,
            "column_name": iss.column_name,
            "row_index": iss.row_index,
            "severity": iss.severity,
            "evidence": iss.evidence,
        }
        recs = generate_candidate_recommendations(df, iss_dict)
        for r_data in recs:
            rec = RepairRecommendation(
                quality_issue_id=iss.id,
                whitelisted_function=r_data["whitelisted_function"],
                candidate_value=r_data["candidate_value"],
                confidence_score=r_data["confidence_score"],
                abstention_flag=r_data["abstention_flag"],
                explanation=r_data.get("explanation"),
                status="proposed" if not r_data["abstention_flag"] else "abstained",
            )
            db.add(rec)
            all_created.append(rec)

    await db.commit()
    for rec in all_created:
        await db.refresh(rec)

    return all_created

