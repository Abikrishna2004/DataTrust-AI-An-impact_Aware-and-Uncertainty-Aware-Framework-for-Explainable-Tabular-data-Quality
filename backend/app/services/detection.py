"""Unified detection service orchestrating Module 3 frozen algorithms:
- Missing values (null detection)
- Exact duplicates (hash duplication)
- Fuzzy duplicates (RapidFuzz + prefix blocking with recall trade-off disclosure)
- Category inconsistencies (normalization + fuzzy clustering)
- Outliers (IQR + Isolation Forest, labeled "unusual", not "incorrect")
- Format violations (regex + date parsing)
- Logical violations (configurable cross-column rules)
- Type mismatches (schema type coercion checks)
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime
from typing import Any
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.issue import DuplicateCluster, QualityIssue
from app.models.quality import AnalysisRuleResult, QualityAnalysis
from app.services.anomaly_detection import detect_iqr_outliers, detect_isolation_forest_outliers
from app.services.duplicate_detection import detect_exact_duplicates, detect_fuzzy_duplicates
from app.services.validation import (
    detect_category_inconsistencies,
    detect_format_violations,
    detect_logical_violations,
    detect_missing_values,
    detect_type_mismatches,
)


SEVERITY_FLOAT_MAP: dict[str, float] = {
    "low": 0.3,
    "medium": 0.6,
    "high": 1.0,
    "critical": 1.0,
}


def _normalize_severity(sev: Any) -> float:
    """Normalize severity string or number to float."""
    if isinstance(sev, (int, float)):
        return float(sev)
    if isinstance(sev, str):
        return SEVERITY_FLOAT_MAP.get(sev.lower(), 0.5)
    return 0.5


def run_detection_pipeline(
    df: pd.DataFrame,
    config: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Execute all frozen detectors on a pandas DataFrame.
    
    Returns structured results containing:
    - issues: list of raw issue dicts
    - duplicate_clusters: list of duplicate cluster dicts
    - detector_summaries: list of rule/detector execution summaries
    - metadata: execution times and disclosure records
    """
    cfg = config or {}
    start_time = time.perf_counter()
    
    all_issues: list[dict[str, Any]] = []
    all_clusters: list[dict[str, Any]] = []
    detector_summaries: list[dict[str, Any]] = []
    
    # 1. Missing Values
    t0 = time.perf_counter()
    missing_issues = detect_missing_values(df)
    t_missing = (time.perf_counter() - t0) * 1000.0
    all_issues.extend(missing_issues)
    detector_summaries.append({
        "detector": "missing_value_detector",
        "dimension": "completeness",
        "violations": len(missing_issues),
        "execution_time_ms": round(t_missing, 2),
        "status": "passed" if len(missing_issues) == 0 else "failed",
    })

    # 2. Exact Duplicates
    t0 = time.perf_counter()
    exact_clusters, exact_issues = detect_exact_duplicates(df)
    t_exact = (time.perf_counter() - t0) * 1000.0
    all_clusters.extend(exact_clusters)
    all_issues.extend(exact_issues)
    detector_summaries.append({
        "detector": "exact_duplicate_detector",
        "dimension": "uniqueness",
        "violations": len(exact_issues),
        "execution_time_ms": round(t_exact, 2),
        "status": "passed" if len(exact_issues) == 0 else "failed",
    })

    # 3. Fuzzy Duplicates (with blocking disclosure)
    t0 = time.perf_counter()
    fuzzy_clusters, fuzzy_issues, fuzzy_disclosure = detect_fuzzy_duplicates(
        df,
        text_columns=cfg.get("fuzzy_text_columns"),
        similarity_threshold=float(cfg.get("fuzzy_threshold", 85.0)),
        prefix_length=int(cfg.get("prefix_length", 3))
    )
    t_fuzzy = (time.perf_counter() - t0) * 1000.0
    all_clusters.extend(fuzzy_clusters)
    all_issues.extend(fuzzy_issues)
    detector_summaries.append({
        "detector": "fuzzy_duplicate_detector",
        "dimension": "uniqueness",
        "violations": len(fuzzy_issues),
        "execution_time_ms": round(t_fuzzy, 2),
        "status": "passed" if len(fuzzy_issues) == 0 else "failed",
        "disclosure": fuzzy_disclosure,
    })

    # 4. Category Inconsistencies
    t0 = time.perf_counter()
    cat_issues = detect_category_inconsistencies(
        df,
        categorical_columns=cfg.get("categorical_columns"),
        similarity_threshold=float(cfg.get("category_threshold", 85.0))
    )
    t_cat = (time.perf_counter() - t0) * 1000.0
    all_issues.extend(cat_issues)
    detector_summaries.append({
        "detector": "category_inconsistency_detector",
        "dimension": "consistency",
        "violations": len(cat_issues),
        "execution_time_ms": round(t_cat, 2),
        "status": "passed" if len(cat_issues) == 0 else "failed",
    })

    # 5. Outliers - IQR (Labeled "unusual" per Scientific Rule 2)
    t0 = time.perf_counter()
    iqr_issues = detect_iqr_outliers(
        df,
        numeric_columns=cfg.get("numeric_columns"),
        iqr_multiplier=float(cfg.get("iqr_multiplier", 1.5))
    )
    t_iqr = (time.perf_counter() - t0) * 1000.0
    all_issues.extend(iqr_issues)
    detector_summaries.append({
        "detector": "iqr_outlier_detector",
        "dimension": "validity",
        "violations": len(iqr_issues),
        "execution_time_ms": round(t_iqr, 2),
        "status": "passed" if len(iqr_issues) == 0 else "failed",
        "note": "Labeled unusual per Scientific Rule 2",
    })

    # 6. Outliers - Isolation Forest (Multivariate, labeled "unusual")
    t0 = time.perf_counter()
    iso_issues = detect_isolation_forest_outliers(
        df,
        numeric_columns=cfg.get("numeric_columns"),
        contamination=cfg.get("contamination", "auto")
    )
    t_iso = (time.perf_counter() - t0) * 1000.0
    all_issues.extend(iso_issues)
    detector_summaries.append({
        "detector": "isolation_forest_detector",
        "dimension": "validity",
        "violations": len(iso_issues),
        "execution_time_ms": round(t_iso, 2),
        "status": "passed" if len(iso_issues) == 0 else "failed",
        "note": "Labeled unusual per Scientific Rule 2",
    })

    # 7. Format Violations
    t0 = time.perf_counter()
    format_issues = detect_format_violations(df, format_rules=cfg.get("format_rules"))
    t_format = (time.perf_counter() - t0) * 1000.0
    all_issues.extend(format_issues)
    detector_summaries.append({
        "detector": "format_violation_detector",
        "dimension": "conformity",
        "violations": len(format_issues),
        "execution_time_ms": round(t_format, 2),
        "status": "passed" if len(format_issues) == 0 else "failed",
    })

    # 8. Type Mismatches
    t0 = time.perf_counter()
    type_issues = detect_type_mismatches(df, expected_types=cfg.get("expected_types"))
    t_type = (time.perf_counter() - t0) * 1000.0
    all_issues.extend(type_issues)
    detector_summaries.append({
        "detector": "type_mismatch_detector",
        "dimension": "validity",
        "violations": len(type_issues),
        "execution_time_ms": round(t_type, 2),
        "status": "passed" if len(type_issues) == 0 else "failed",
    })

    # 9. Logical Violations
    t0 = time.perf_counter()
    logical_issues = detect_logical_violations(df, constraints=cfg.get("constraints"))
    t_log = (time.perf_counter() - t0) * 1000.0
    all_issues.extend(logical_issues)
    detector_summaries.append({
        "detector": "logical_violation_detector",
        "dimension": "integrity",
        "violations": len(logical_issues),
        "execution_time_ms": round(t_log, 2),
        "status": "passed" if len(logical_issues) == 0 else "failed",
    })

    total_time_ms = (time.perf_counter() - start_time) * 1000.0

    return {
        "issues": all_issues,
        "duplicate_clusters": all_clusters,
        "detector_summaries": detector_summaries,
        "metadata": {
            "total_execution_time_ms": round(total_time_ms, 2),
            "total_issues_found": len(all_issues),
            "total_clusters_found": len(all_clusters),
        }
    }


async def execute_and_persist_detection(
    quality_analysis_id: uuid.UUID,
    df: pd.DataFrame,
    db: AsyncSession,
    config: dict[str, Any] | None = None
) -> QualityAnalysis:
    """Run detection and persist issues, clusters, and rule results into database."""
    # Find analysis record
    stmt = select(QualityAnalysis).where(QualityAnalysis.id == quality_analysis_id)
    res = await db.execute(stmt)
    analysis = res.scalar_one_or_none()
    if not analysis:
        raise ValueError(f"Analysis with ID {quality_analysis_id} not found.")

    analysis.status = "running"
    analysis.started_at = datetime.utcnow()
    await db.commit()

    # Run detection
    results = run_detection_pipeline(df, config=config)
    
    # Persist duplicate clusters
    for c_dict in results["duplicate_clusters"]:
        cluster = DuplicateCluster(
            quality_analysis_id=analysis.id,
            cluster_label=c_dict["cluster_label"],
            record_indices=c_dict["record_indices"],
            similarity_score=float(c_dict["similarity_score"]),
            status=c_dict.get("status", "unresolved"),
            evidence=c_dict.get("evidence"),
        )
        db.add(cluster)

    # Persist rule summaries as AnalysisRuleResult
    rule_map: dict[str, uuid.UUID] = {}
    for summary in results["detector_summaries"]:
        rule_result = AnalysisRuleResult(
            quality_analysis_id=analysis.id,
            status=summary["status"],
            violation_count=summary["violations"],
            execution_time_ms=summary["execution_time_ms"],
            details={
                "detector": summary["detector"],
                "dimension": summary["dimension"],
                "disclosure": summary.get("disclosure"),
                "note": summary.get("note"),
            }
        )
        db.add(rule_result)
        await db.flush()
        rule_map[summary["detector"]] = rule_result.id

    # Persist issues
    detector_issue_type_map = {
        "missing_value": "missing_value_detector",
        "exact_duplicate": "exact_duplicate_detector",
        "fuzzy_duplicate": "fuzzy_duplicate_detector",
        "category_inconsistency": "category_inconsistency_detector",
        "numerical_anomaly": "iqr_outlier_detector",
        "multivariate_anomaly": "isolation_forest_detector",
        "format_violation": "format_violation_detector",
        "type_mismatch": "type_mismatch_detector",
        "logical_violation": "logical_violation_detector",
    }

    for issue_dict in results["issues"]:
        i_type = issue_dict.get("issue_type", "unknown")
        matched_detector = detector_issue_type_map.get(i_type)
        r_id = rule_map.get(matched_detector) if matched_detector else None
        
        issue = QualityIssue(
            quality_analysis_id=analysis.id,
            rule_result_id=r_id,
            issue_unit=issue_dict.get("issue_unit", "cell"),
            issue_type=i_type,
            column_name=issue_dict.get("column_name"),
            row_index=issue_dict.get("row_index"),
            column_index=issue_dict.get("column_index"),
            severity=_normalize_severity(issue_dict.get("severity", 0.5)),
            impact_score=float(issue_dict.get("impact_score", 0.5)),
            evidence=issue_dict.get("evidence", {}),
            status=issue_dict.get("status", "detected"),
        )
        db.add(issue)

    # Scientific Rule 1: Trust score measures compliance with selected checks, never factual truth
    # Compute compliance score: 1.0 - (weighted violations / total cells)
    total_cells = max(1, len(df) * max(1, len(df.columns)))
    weighted_violations = sum(
        _normalize_severity(iss.get("severity", 0.5)) for iss in results["issues"]
    )
    compliance_score = max(0.0, min(100.0, 100.0 * (1.0 - (weighted_violations / total_cells))))
    
    analysis.trust_score = round(compliance_score, 2)
    analysis.score_breakdown = {
        "semantics": "Measures compliance with selected quality checks. Does not guarantee factual accuracy.",
        "checks_executed": len(results["detector_summaries"]),
        "total_violations": len(results["issues"]),
        "total_cells_evaluated": total_cells,
        "detector_results": results["detector_summaries"],
    }
    analysis.status = "completed"
    analysis.completed_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(analysis)
    return analysis
