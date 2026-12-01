"""Issues API endpoints for Module 5 (recommendations) and Module 6 (explanations).
- POST /issues/{id}/recommendations: Generate calibrated candidate repair recommendations
- POST /issues/{id}/explain: Generate safety-guarded explanation
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_issue_ownership
from app.db.session import get_async_db
from app.models.issue import QualityIssue
from app.models.repair import RepairRecommendation
from app.schemas.repair import RepairRecommendationRead
from app.services.explanation import ExplanationOutput, generate_explanation
from app.services.ingestion import parse_tabular_data
from app.services.uncertainty import generate_candidate_recommendations
from app.storage import get_storage_backend
from app.storage.base import StorageBackend
from app.utils.file_validation import detect_magic_bytes, sanitize_filename

router = APIRouter()


class ExplainRequest(BaseModel):
    use_llm: bool = True
    timeout_seconds: float = 3.0


@router.post(
    "/{issue_id}/recommendations",
    response_model=list[RepairRecommendationRead],
    summary="Generate calibrated whitelisted recommendations for an issue",
)
async def generate_issue_recommendations(
    issue: Annotated[QualityIssue, Depends(require_issue_ownership)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    storage: Annotated[StorageBackend, Depends(get_storage_backend)],
) -> list[RepairRecommendation]:
    """Generate whitelisted repair candidate recommendations with uncertainty calibration."""
    analysis = issue.quality_analysis
    version = analysis.dataset_version

    # Load dataframe to calculate candidate values
    raw_content = await storage.get_file(version.storage_uri)
    filename = sanitize_filename(version.storage_uri.split("/")[-1])
    detected_type = detect_magic_bytes(raw_content)
    df, _, _ = parse_tabular_data(raw_content, filename, detected_type)

    issue_dict = {
        "id": issue.id,
        "issue_unit": issue.issue_unit,
        "issue_type": issue.issue_type,
        "column_name": issue.column_name,
        "row_index": issue.row_index,
        "severity": issue.severity,
        "evidence": issue.evidence,
    }

    raw_recs = generate_candidate_recommendations(df, issue_dict)
    created_recs: list[RepairRecommendation] = []

    for rec_data in raw_recs:
        rec = RepairRecommendation(
            quality_issue_id=issue.id,
            whitelisted_function=rec_data["whitelisted_function"],
            candidate_value=rec_data["candidate_value"],
            confidence_score=rec_data["confidence_score"],
            abstention_flag=rec_data["abstention_flag"],
            explanation=rec_data.get("explanation"),
            status="proposed" if not rec_data["abstention_flag"] else "abstained",
        )
        db.add(rec)
        created_recs.append(rec)

    await db.commit()
    for rec in created_recs:
        await db.refresh(rec)

    return created_recs


@router.post(
    "/{issue_id}/explain",
    response_model=ExplanationOutput,
    summary="Generate structured explanation with safety guardrails",
)
async def explain_issue(
    issue: Annotated[QualityIssue, Depends(require_issue_ownership)],
    request_body: ExplainRequest | None = None,
) -> ExplanationOutput:
    """Generate structured, hallucination-rejected explanation."""
    req = request_body or ExplainRequest()
    issue_dict = {
        "id": str(issue.id),
        "issue_type": issue.issue_type,
        "column_name": issue.column_name,
        "row_index": issue.row_index,
        "severity": issue.severity,
        "evidence": issue.evidence,
    }
    explanation = await generate_explanation(
        issue=issue_dict,
        use_llm=req.use_llm,
        timeout_seconds=req.timeout_seconds,
    )
    return explanation
