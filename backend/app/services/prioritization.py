"""Module 4: Issue Prioritization and Ranking Service.

Implements:
- Weighted priority scoring: Priority = w_impact*Impact + w_sev*Severity + w_conf*Confidence
  Default weights: 0.50 * Impact + 0.30 * Severity + 0.20 * Confidence (min-max normalized)
- Correction risk assessment (shown separately; limits automatic recommendations)
- Baseline ranking strategies:
  1. Frequency-based
  2. Severity-based
  3. Random
  4. Oracle (ground-truth impact)
"""
from __future__ import annotations

import random
from typing import Any

DEFAULT_WEIGHTS = {
    "impact": 0.50,
    "severity": 0.30,
    "confidence": 0.20,
}


SEV_MAP = {
    "low": 0.3,
    "medium": 0.6,
    "high": 1.0,
    "critical": 1.0,
}


def _to_float_sev(val: Any) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        return SEV_MAP.get(val.lower().strip(), 0.5)
    return 0.5


def _min_max_scale(values: list[float]) -> list[float]:
    """Min-max normalize a list of floats to [0.0, 1.0]."""
    if not values:
        return []
    min_v = float(min(values))
    max_v = float(max(values))
    if max_v - min_v < 1e-9:
        return [1.0 for _ in values] if max_v > 0 else [0.0 for _ in values]
    return [(v - min_v) / (max_v - min_v) for v in values]


def compute_correction_risk(
    issue: dict[str, Any],
    confidence: float
) -> float:
    """Assess modification risk of applying a proposed repair.
    
    Correction risk is evaluated separately from priority and acts as an
    operational gate to prevent risky or irreversible automated mutations.
    
    Factors:
    - High epistemic uncertainty / low confidence increases risk.
    - Row-level deletions or duplicate mergers carry higher structural risk.
    - Severe statistical anomalies carry higher distortion risk.
    """
    base_risk = 1.0 - min(1.0, max(0.0, confidence))

    i_unit = issue.get("issue_unit", "cell")
    i_type = issue.get("issue_type", "")

    if i_unit == "row" or "duplicate" in i_type:
        base_risk = min(1.0, base_risk + 0.25)
    elif i_type == "multivariate_anomaly":
        base_risk = min(1.0, base_risk + 0.20)
    elif i_type == "missing_value":
        # Missing value imputation is generally lower structural risk
        base_risk = max(0.05, base_risk - 0.10)

    return round(float(base_risk), 4)


def compute_prioritization(
    issues: list[dict[str, Any]],
    impact_scores: dict[str, float] | None = None,
    weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Compute normalized priority scores and correction risk for detected issues.
    
    Formula:
        Priority = w_i * Impact_norm + w_s * Severity_norm + w_c * Confidence_norm
    """
    if not issues:
        return []

    w = weights or DEFAULT_WEIGHTS
    w_impact = float(w.get("impact", 0.50))
    w_sev = float(w.get("severity", 0.30))
    w_conf = float(w.get("confidence", 0.20))
    w_total = w_impact + w_sev + w_conf
    if w_total > 0:
        w_impact /= w_total
        w_sev /= w_total
        w_conf /= w_total

    # Extract raw values
    raw_impacts: list[float] = []
    raw_severities: list[float] = []
    raw_confidences: list[float] = []

    for idx, iss in enumerate(issues):
        iss_id = str(iss.get("id", idx))
        imp = impact_scores.get(iss_id, iss.get("impact_score", 0.0)) if impact_scores else iss.get("impact_score", 0.0)
        sev = iss.get("severity", 0.5)
        # Confidence can be stored in evidence or default from severity
        conf = iss.get("evidence", {}).get("confidence", 0.8) if isinstance(iss.get("evidence"), dict) else 0.8

        raw_impacts.append(float(imp if imp is not None else 0.0))
        raw_severities.append(_to_float_sev(sev))
        raw_confidences.append(float(conf if conf is not None else 0.8))

    norm_impacts = _min_max_scale(raw_impacts)
    norm_severities = _min_max_scale(raw_severities)
    norm_confidences = _min_max_scale(raw_confidences)

    prioritized_list: list[dict[str, Any]] = []

    for i, iss in enumerate(issues):
        p_score = (
            (w_impact * norm_impacts[i]) +
            (w_sev * norm_severities[i]) +
            (w_conf * norm_confidences[i])
        )
        c_risk = compute_correction_risk(iss, raw_confidences[i])

        prioritized_list.append({
            "issue": iss,
            "issue_id": iss.get("id"),
            "raw_impact": round(raw_impacts[i], 4),
            "normalized_impact": round(norm_impacts[i], 4),
            "raw_severity": round(raw_severities[i], 4),
            "normalized_severity": round(norm_severities[i], 4),
            "confidence": round(raw_confidences[i], 4),
            "priority_score": round(p_score, 4),
            "correction_risk": c_risk,
            # Operational recommendation: High risk or high priority requires manual review
            "triage_recommendation": (
                "manual_review_required" if (c_risk > 0.40 or p_score > 0.70)
                else "eligible_for_auto_repair"
            ),
        })

    # Sort descending by priority score
    prioritized_list.sort(key=lambda item: item["priority_score"], reverse=True)
    return prioritized_list


# =========================================================================
# Baseline Ranking Strategies
# =========================================================================

def rank_by_frequency(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Baseline 1: Prioritize issues by frequency of issue type / column occurrence."""
    if not issues:
        return []

    # Count frequency by (issue_type, column_name)
    freq_map: dict[tuple[str, str | None], int] = {}
    for iss in issues:
        key = (iss.get("issue_type", ""), iss.get("column_name"))
        freq_map[key] = freq_map.get(key, 0) + 1

    ranked = sorted(
        issues,
        key=lambda iss: freq_map.get((iss.get("issue_type", ""), iss.get("column_name")), 0),
        reverse=True
    )
    return ranked


def rank_by_severity(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Baseline 2: Prioritize issues strictly by detector static severity."""
    if not issues:
        return []

    ranked = sorted(issues, key=lambda iss: _to_float_sev(iss.get("severity", 0.5)), reverse=True)
    return ranked


def rank_by_random(issues: list[dict[str, Any]], seed: int = 42) -> list[dict[str, Any]]:
    """Baseline 3: Uniformly random permutation of issues."""
    if not issues:
        return []
    shuffled = list(issues)
    rng = random.Random(seed)
    rng.shuffle(shuffled)
    return shuffled


def rank_by_oracle(
    issues: list[dict[str, Any]],
    ground_truth_impacts: dict[str, float]
) -> list[dict[str, Any]]:
    """Baseline 4 (Oracle): Optimal ranking by exact ground-truth downstream impact."""
    if not issues:
        return []

    def get_gt_impact(iss: dict[str, Any], idx: int) -> float:
        iss_id = str(iss.get("id", idx))
        return float(ground_truth_impacts.get(iss_id, 0.0))

    ranked = sorted(
        enumerate(issues),
        key=lambda pair: get_gt_impact(pair[1], pair[0]),
        reverse=True
    )
    return [item[1] for item in ranked]
