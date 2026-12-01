from typing import Annotated, Any
from fastapi import APIRouter, Depends

from app.api.deps import (
    require_analysis_ownership,
    require_issue_ownership,
    require_repair_ownership,
    require_report_ownership,
)
from app.models.issue import QualityIssue
from app.models.quality import QualityAnalysis, QualityProfile
from app.models.repair import RepairRecommendation

router = APIRouter()


@router.get("/analyses/{analysis_id}", summary="Get Owned Analysis")
async def get_analysis(
    analysis: Annotated[QualityAnalysis, Depends(require_analysis_ownership)],
) -> dict[str, Any]:
    """Retrieve quality analysis if owned by current user (or 403/404)."""
    return {
        "id": str(analysis.id),
        "status": analysis.status,
    }


@router.get("/issues/{issue_id}", summary="Get Owned Issue")
async def get_issue(
    issue: Annotated[QualityIssue, Depends(require_issue_ownership)],
) -> dict[str, Any]:
    """Retrieve quality issue if owned by current user (or 403/404)."""
    return {
        "id": str(issue.id),
        "issue_type": issue.issue_type,
    }


@router.get("/repairs/{repair_id}", summary="Get Owned Repair")
async def get_repair(
    repair: Annotated[RepairRecommendation, Depends(require_repair_ownership)],
) -> dict[str, Any]:
    """Retrieve repair recommendation if owned by current user (or 403/404)."""
    return {
        "id": str(repair.id),
        "whitelisted_function": repair.whitelisted_function,
    }


@router.get("/reports/{report_id}", summary="Get Owned Report")
async def get_report(
    report: Annotated[QualityProfile, Depends(require_report_ownership)],
) -> dict[str, Any]:
    """Retrieve quality report if owned by current user (or 403/404)."""
    return {
        "id": str(report.id),
        "dataset_version_id": str(report.dataset_version_id),
    }
