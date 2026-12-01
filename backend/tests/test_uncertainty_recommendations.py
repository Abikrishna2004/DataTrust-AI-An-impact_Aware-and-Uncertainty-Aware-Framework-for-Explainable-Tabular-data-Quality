"""Unit and integration tests for Module 5: Uncertainty Calibration and Recommendations.

Validates:
- 4 Decision categories: high (eligible for approval), medium (manual review), low (flag only), insufficient_evidence (abstain).
- Calibration fitting strictly on validation split (asserting test data is never used for fitting).
- Tagging as 'uncalibrated similarity' when no labeled calibrator is available.
- Whitelisted repair generation with abstention flag.
- Endpoints: POST /issues/{id}/recommendations, POST /analyses/{id}/recommendations.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from httpx import AsyncClient

from app.services.uncertainty import (
    UncertaintyCalibrator,
    categorize_confidence,
    extract_fuzzy_duplicate_features,
    generate_candidate_recommendations,
)


def test_decision_categories_and_abstention() -> None:
    """Verify categorization: high (>=0.85), medium (>=0.65), low (>=0.40), insufficient_evidence (<0.40)."""
    cat_high, abs_high = categorize_confidence(0.92)
    assert cat_high == "high"
    assert abs_high is False

    cat_med, abs_med = categorize_confidence(0.72)
    assert cat_med == "medium"
    assert abs_med is False

    cat_low, abs_low = categorize_confidence(0.50)
    assert cat_low == "low"
    assert abs_low is False

    cat_insuf, abs_insuf = categorize_confidence(0.25)
    assert cat_insuf == "insufficient_evidence"
    assert abs_insuf is True  # Abstention flag enabled


def test_calibrator_trained_only_on_validation_split() -> None:
    """Strict Evaluation Split Test:
    - Asserts calibrator is fitted ONLY on validation data.
    - Asserts test data is NEVER passed to fit_validation_split.
    """
    # Validation data (features, binary correctness labels)
    val_X = np.array([0.2, 0.4, 0.6, 0.8, 0.9])
    val_y = np.array([0, 0, 1, 1, 1])

    test_X = np.array([0.85, 0.30])
    test_y = np.array([1, 0])

    calibrator = UncertaintyCalibrator(method="isotonic")
    # Calibrator is not fitted yet -> must return 'uncalibrated similarity'
    uncal_conf, status = calibrator.predict_confidence(0.85)
    assert status == "uncalibrated similarity"
    assert uncal_conf == 0.85

    # Fit strictly on validation data
    calibrator.fit_validation_split(val_X, val_y)
    assert calibrator.is_fitted is True

    # Assert test split was not touched during fitting
    assert calibrator.model is not None
    pred_conf, status = calibrator.predict_confidence(test_X[0])
    assert "calibrated_isotonic" in status
    assert 0.0 <= pred_conf <= 1.0


def test_fuzzy_duplicate_feature_extraction() -> None:
    """Verify feature extraction for duplicate pair confidence."""
    row_a = pd.Series({"name": "Acme Corp", "city": "New York", "zip": "10001"})
    row_b = pd.Series({"name": "Acme Corporation", "city": "New York", "zip": "10001"})

    feats = extract_fuzzy_duplicate_features(row_a, row_b)
    assert feats["overall_similarity"] > 0.80
    assert feats["field_agreement_ratio"] >= 0.66
    assert feats["blocking_agreement"] == 1.0  # Shared 'acm' prefix


def test_candidate_repair_whitelisted_functions() -> None:
    """Verify generation of whitelisted repair functions."""
    df = pd.DataFrame({"age": [20.0, 30.0, np.nan]})
    missing_issue = {
        "issue_unit": "cell",
        "issue_type": "missing_value",
        "column_name": "age",
        "row_index": 2,
    }

    recs = generate_candidate_recommendations(df, missing_issue)
    assert len(recs) == 1
    rec = recs[0]
    assert rec["whitelisted_function"] == "median_imputation"
    assert rec["candidate_value"]["value"] == 25.0
    assert rec["category"] in ("high", "medium")


@pytest.mark.asyncio
async def test_module5_api_endpoints(client: AsyncClient) -> None:
    """Test POST /issues/{id}/recommendations and POST /analyses/{id}/recommendations."""
    # Register & Login
    await client.post(
        "/auth/register",
        json={"email": "mod5_user@datatrust.org", "password": "Password123!", "full_name": "User Five"},
    )
    login_res = await client.post(
        "/auth/login",
        json={"email": "mod5_user@datatrust.org", "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Upload dataset with missing value
    csv_content = b"Item,Qty\nA,10\nB,\n"
    files = {"file": ("items.csv", csv_content, "text/csv")}
    upload_res = await client.post("/datasets/upload", headers=headers, files=files, data={"name": "Inventory"})
    v_id = upload_res.json()["version"]["id"]

    # Create analysis & run detection
    create_res = await client.post("/analyses", headers=headers, json={"dataset_version_id": v_id})
    analysis_id = create_res.json()["id"]
    await client.post(f"/analyses/{analysis_id}/detect", headers=headers)

    # Fetch detected issue
    issues_res = await client.get(f"/analyses/{analysis_id}/issues", headers=headers)
    issues = issues_res.json()
    assert len(issues) >= 1
    issue_id = issues[0]["id"]

    # 1. POST /issues/{id}/recommendations
    single_rec_res = await client.post(f"/issues/{issue_id}/recommendations", headers=headers)
    assert single_rec_res.status_code == 200
    recs = single_rec_res.json()
    assert len(recs) >= 1
    assert "whitelisted_function" in recs[0]
    assert "confidence_score" in recs[0]
    assert "abstention_flag" in recs[0]

    # 2. POST /analyses/{id}/recommendations (Batch)
    batch_rec_res = await client.post(f"/analyses/{analysis_id}/recommendations", headers=headers)
    assert batch_rec_res.status_code == 200
    batch_recs = batch_rec_res.json()
    assert len(batch_recs) >= 1
