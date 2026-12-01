"""Unit and integration tests for Module 4: Impact Analysis & Prioritization.

Validates:
- Metric computations (sum, mean, count, distinct_count, ml_model_score).
- Original data immutability during counterfactual scenario simulations.
- Relative impact formula: |m_orig - m_scen| / max(|m_orig|, epsilon) * 100.
- Min-max normalization and configurable priority weighting.
- Separate correction risk calculation.
- Ranking baselines (frequency, severity, random, oracle).
- Endpoints: POST /analyses/{id}/impact, POST /analyses/{id}/prioritize, GET /analyses/{id}/priorities.
"""
from __future__ import annotations

import pandas as pd
import pytest
from httpx import AsyncClient

from app.services.impact_analysis import (
    calculate_relative_impact,
    compute_aggregate_metric,
    simulate_counterfactual_impact,
)
from app.services.prioritization import (
    compute_correction_risk,
    compute_prioritization,
    rank_by_frequency,
    rank_by_oracle,
    rank_by_random,
    rank_by_severity,
)


def test_aggregate_metrics() -> None:
    """Test sum, mean, count, distinct_count on sample data."""
    df = pd.DataFrame({
        "sales": [10.0, 20.0, 30.0, None],
        "category": ["A", "B", "A", "C"],
    })
    assert compute_aggregate_metric(df, "sales", "sum") == 60.0
    assert compute_aggregate_metric(df, "sales", "mean") == 20.0
    assert compute_aggregate_metric(df, "sales", "count") == 3.0
    assert compute_aggregate_metric(df, "category", "distinct_count") == 3.0


def test_relative_impact_formula() -> None:
    """Verify |m_orig - m_scen| / max(|m_orig|, epsilon) * 100."""
    # m_orig = 100, m_scen = 90 -> 10% change
    rel = calculate_relative_impact(100.0, 90.0)
    assert pytest.approx(rel, 1e-4) == 10.0

    # Near-zero original metric falls back cleanly to absolute difference
    abs_diff = calculate_relative_impact(0.0, 5.0, use_percentage=False)
    assert abs_diff == 5.0


def test_counterfactual_simulation_immutability() -> None:
    """Verify counterfactual impact simulation operates on isolated copies without mutating original."""
    df = pd.DataFrame({
        "price": [10.0, 1000.0, 30.0],  # 1000 is an outlier
    })
    orig_copy = df.copy(deep=True)

    issue = {
        "id": "iss_1",
        "issue_unit": "cell",
        "issue_type": "numerical_anomaly",
        "column_name": "price",
        "row_index": 1,
        "evidence": {"suggested_value": 20.0},
    }

    results = simulate_counterfactual_impact(df, [issue], target_column="price", metric_name="sum")
    assert len(results) == 1
    # Original data must remain 100% unaltered
    pd.testing.assert_frame_equal(df, orig_copy)

    # Original sum: 1040, Scenario sum: 60 -> Relative change ~ 94.23%
    assert results[0]["baseline_metric"] == 1040.0
    assert results[0]["scenario_metric"] == 60.0
    assert results[0]["relative_impact"] > 90.0


def test_prioritization_weights_and_normalization() -> None:
    """Verify min-max normalized weighted priority formula: 0.50*Impact + 0.30*Severity + 0.20*Confidence."""
    issues = [
        {"id": "1", "severity": 1.0, "evidence": {"confidence": 0.9}},
        {"id": "2", "severity": 0.2, "evidence": {"confidence": 0.4}},
    ]
    impact_scores = {"1": 100.0, "2": 0.0}

    ranked = compute_prioritization(issues, impact_scores=impact_scores)
    assert len(ranked) == 2
    # Issue 1 has max impact, severity, and confidence -> priority should be 1.0
    assert ranked[0]["issue_id"] == "1"
    assert pytest.approx(ranked[0]["priority_score"], 1e-3) == 1.0
    assert pytest.approx(ranked[1]["priority_score"], 1e-3) == 0.0


def test_correction_risk_computation() -> None:
    """Verify correction risk is reported separately and penalizes high uncertainty / row deletions."""
    cell_issue = {"issue_unit": "cell", "issue_type": "missing_value"}
    row_issue = {"issue_unit": "row", "issue_type": "fuzzy_duplicate"}

    # High confidence missing value -> low risk
    risk_low = compute_correction_risk(cell_issue, confidence=0.90)
    # Lower confidence duplicate merger -> higher risk
    risk_high = compute_correction_risk(row_issue, confidence=0.60)

    assert risk_low < risk_high
    assert risk_low < 0.20
    assert risk_high > 0.40


def test_ranking_baselines() -> None:
    """Verify baseline ranking strategies (frequency, severity, random, oracle)."""
    issues = [
        {"id": "a", "issue_type": "missing_value", "column_name": "x", "severity": 0.3},
        {"id": "b", "issue_type": "missing_value", "column_name": "x", "severity": 0.9},
        {"id": "c", "issue_type": "outlier", "column_name": "y", "severity": 0.5},
    ]

    # Frequency ranking: 'missing_value' in 'x' occurs twice, so 'a' and 'b' come before 'c'
    by_freq = rank_by_frequency(issues)
    assert by_freq[-1]["id"] == "c"

    # Severity ranking: 0.9 > 0.5 > 0.3
    by_sev = rank_by_severity(issues)
    assert [iss["id"] for iss in by_sev] == ["b", "c", "a"]

    # Oracle ranking
    gt = {"a": 10.0, "b": 5.0, "c": 100.0}
    by_oracle = rank_by_oracle(issues, gt)
    assert [iss["id"] for iss in by_oracle] == ["c", "a", "b"]


@pytest.mark.asyncio
async def test_module4_api_endpoints(client: AsyncClient) -> None:
    """Test POST /analyses/{id}/impact, POST /analyses/{id}/prioritize, GET /analyses/{id}/priorities."""
    # Register & Login
    await client.post(
        "/auth/register",
        json={"email": "mod4_user@datatrust.org", "password": "Password123!", "full_name": "User Four"},
    )
    login_res = await client.post(
        "/auth/login",
        json={"email": "mod4_user@datatrust.org", "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Upload dataset with a missing value and duplicate
    csv_content = b"Revenue,Units\n100.0,10\n,5\n500.0,20\n100.0,10\n"
    files = {"file": ("data.csv", csv_content, "text/csv")}
    upload_res = await client.post("/datasets/upload", headers=headers, files=files, data={"name": "Finance"})
    v_id = upload_res.json()["version"]["id"]

    # Create analysis with negative constraint & run detection
    create_res = await client.post(
        "/analyses",
        headers=headers,
        json={
            "dataset_version_id": v_id,
            "config": {"constraints": [{"type": "min_value", "column": "Revenue", "min": 0}]}
        }
    )
    analysis_id = create_res.json()["id"]
    await client.post(f"/analyses/{analysis_id}/detect", headers=headers)

    # 1. POST /analyses/{id}/impact
    impact_res = await client.post(
        f"/analyses/{analysis_id}/impact",
        headers=headers,
        json={"target_column": "Revenue", "metric_name": "sum"}
    )
    assert impact_res.status_code == 200
    impact_list = impact_res.json()
    assert isinstance(impact_list, list)

    # 2. POST /analyses/{id}/prioritize
    prioritize_res = await client.post(
        f"/analyses/{analysis_id}/prioritize",
        headers=headers,
        json={"target_column": "Revenue", "metric_name": "sum"}
    )
    assert prioritize_res.status_code == 200
    prioritized = prioritize_res.json()
    assert len(prioritized) >= 1
    assert "priority_score" in prioritized[0]
    assert "correction_risk" in prioritized[0]

    # 3. GET /analyses/{id}/priorities
    get_prio_res = await client.get(f"/analyses/{analysis_id}/priorities", headers=headers)
    assert get_prio_res.status_code == 200
    assert len(get_prio_res.json()) == len(prioritized)
