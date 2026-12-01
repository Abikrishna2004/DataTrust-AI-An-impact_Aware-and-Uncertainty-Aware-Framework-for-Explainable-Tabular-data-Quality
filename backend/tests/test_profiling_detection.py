"""Unit and integration tests for Module 2 (profiling) and Module 3 (detection).

Validates:
- Statistical accuracy of profiling (moments, distributions, correlations).
- Missingness pattern association tests and mandatory scientific disclaimer for MCAR/MAR.
- Detection algorithms (exact & fuzzy duplicates, outliers labeled 'unusual', validation rules).
- API endpoints: POST/GET /analyses, /profile, /detect, /issues.
"""
from __future__ import annotations

import io
import uuid
import numpy as np
import pandas as pd
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dataset import Dataset, DatasetVersion
from app.models.quality import QualityAnalysis
from app.services.anomaly_detection import detect_iqr_outliers, detect_isolation_forest_outliers
from app.services.detection import run_detection_pipeline
from app.services.duplicate_detection import detect_exact_duplicates, detect_fuzzy_duplicates
from app.services.profiling import calculate_cramers_v, compute_dataset_profile
from app.services.validation import (
    detect_category_inconsistencies,
    detect_format_violations,
    detect_logical_violations,
    detect_missing_values,
    detect_type_mismatches,
)


# =========================================================================
# 1. Module 2: Profiling Unit Tests
# =========================================================================

def test_profiling_numeric_and_distribution_stats() -> None:
    """Test numeric stats, quantiles, and SciPy normaltest on synthetic data."""
    np.random.seed(42)
    # Generate Gaussian distribution with mean 50, std 5
    gaussian_data = np.random.normal(loc=50.0, scale=5.0, size=500)
    df = pd.DataFrame({
        "score": gaussian_data,
        "category": ["A"] * 250 + ["B"] * 250,
    })

    profile = compute_dataset_profile(df)
    assert profile["row_count"] == 500
    assert profile["column_count"] == 2

    score_stats = profile["numeric_analysis"]["score"]
    assert pytest.approx(score_stats["mean"], abs=1.0) == 50.0
    assert pytest.approx(score_stats["std"], abs=1.0) == 5.0
    assert "distribution_tests" in score_stats
    assert score_stats["distribution_tests"]["dagostino_normality"]["p_value"] > 0.01  # Gaussian distribution passes normaltest


def test_profiling_cramers_v() -> None:
    """Test Cramér's V correlation between categorical variables."""
    # Perfectly correlated categories
    s1 = pd.Series(["A", "A", "B", "B", "C", "C"])
    s2 = pd.Series(["X", "X", "Y", "Y", "Z", "Z"])
    cv = calculate_cramers_v(s1, s2)
    assert cv is not None
    assert cv > 0.8  # Strong association


def test_profiling_missingness_mcar_mar_disclaimer() -> None:
    """Verify missingness pattern analysis includes the mandatory scientific disclaimer."""
    df = pd.DataFrame({
        "age": [25, 30, np.nan, 40, np.nan, 55],
        "income": [50000, 60000, 70000, 80000, 90000, 100000],
        "city": ["NY", "LA", "NY", "SF", "LA", "NY"],
    })
    profile = compute_dataset_profile(df)
    missing_analysis = profile["missing_analysis"]

    assert missing_analysis["total_missing_cells"] == 2
    assert "scientific_disclaimer" in missing_analysis
    assert "cannot be proven from the observed data alone" in missing_analysis["scientific_disclaimer"]
    assert "pattern_association_tests" in missing_analysis
    assert "age" in missing_analysis["pattern_association_tests"]


def test_profiling_sampling_disclosure() -> None:
    """Verify large datasets disclose deterministic sampling method."""
    # Create DataFrame exceeding default sample threshold for testing
    df = pd.DataFrame({"x": range(100)})
    profile = compute_dataset_profile(df, sample_threshold=50)
    assert profile["metadata"]["sampling_applied"] is True
    assert profile["metadata"]["sample_size"] == 50
    assert "Deterministic head sample of 50 rows" in profile["metadata"]["sampling_method"]


# =========================================================================
# 2. Module 3: Detection Unit Tests
# =========================================================================

def test_detect_exact_duplicates() -> None:
    """Verify exact duplicate row identification and cluster formation."""
    df = pd.DataFrame({
        "id": [1, 2, 2, 3],
        "name": ["Alice", "Bob", "Bob", "Charlie"],
    })
    clusters, issues = detect_exact_duplicates(df)
    assert len(clusters) == 1
    assert clusters[0]["record_indices"] == [1, 2]
    assert len(issues) == 1
    assert issues[0]["row_index"] == 2
    assert issues[0]["issue_type"] == "exact_duplicate"


def test_detect_fuzzy_duplicates_and_disclosure() -> None:
    """Verify RapidFuzz duplicate detection with prefix blocking disclosure."""
    df = pd.DataFrame({
        "name": ["Microsoft Corporation", "Microsoft Corp", "Apple Inc", "Google LLC"],
    })
    clusters, issues, disclosure = detect_fuzzy_duplicates(df, text_columns=["name"], similarity_threshold=80.0)
    assert "blocking_strategy" in disclosure
    assert "recall_tradeoff" in disclosure
    assert len(clusters) >= 1
    assert clusters[0]["similarity_score"] >= 0.80


def test_outlier_detection_labeled_unusual() -> None:
    """Verify Scientific Rule 2: Outliers must be labeled 'unusual', never 'incorrect'."""
    df = pd.DataFrame({
        "val": [10, 11, 10, 12, 11, 10, 12, 1000],  # 1000 is an extreme outlier
    })
    iqr_issues = detect_iqr_outliers(df, numeric_columns=["val"])
    assert len(iqr_issues) == 1
    assert iqr_issues[0]["row_index"] == 7
    # Mandatory Rule 2 verification
    assert iqr_issues[0]["evidence"]["classification"] == "unusual"
    assert iqr_issues[0]["evidence"]["classification"] != "incorrect"


def test_detect_category_inconsistencies() -> None:
    """Verify casing and fuzzy typo detection in categories."""
    df = pd.DataFrame({
        "status": ["Active", "active", "ACTIVE", "Pending", "Pendng"],
    })
    issues = detect_category_inconsistencies(df, categorical_columns=["status"])
    assert len(issues) >= 1
    issue_types = [iss["issue_type"] for iss in issues]
    assert "category_inconsistency" in issue_types


def test_detect_format_and_logical_violations() -> None:
    """Verify regex format violations and cross-column constraints."""
    df = pd.DataFrame({
        "email": ["valid@test.com", "not-an-email"],
        "quantity": [5, -2],
        "unit_price": [10.0, -5.0],
    })
    fmt_issues = detect_format_violations(df)
    assert len(fmt_issues) == 1
    assert fmt_issues[0]["column_name"] == "email"

    log_issues = detect_logical_violations(df, constraints=[
        {"type": "min_value", "column": "quantity", "min": 0},
    ])
    assert len(log_issues) == 1
    assert log_issues[0]["row_index"] == 1


# =========================================================================
# 3. Integration & API Endpoints Tests
# =========================================================================

async def get_auth_token(client: AsyncClient, email: str = "analyst_mod23@datatrust.org") -> str:
    """Helper to register and login a user."""
    await client.post(
        "/auth/register",
        json={"email": email, "password": "StrongPassword123!", "full_name": "Test Analyst"},
    )
    res = await client.post(
        "/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_analyses_profile_and_detection_pipeline(client: AsyncClient) -> None:
    """Full end-to-end integration test:
    1. Upload CSV
    2. Create Quality Analysis
    3. Run POST /analyses/{id}/profile & GET /analyses/{id}/profile
    4. Run POST /analyses/{id}/detect & GET /analyses/{id}/issues
    """
    token = await get_auth_token(client, "analyst_full@datatrust.org")
    headers = {"Authorization": f"Bearer {token}"}

    # Upload test dataset with known dirty patterns
    csv_content = (
        b"InvoiceNo,StockCode,Quantity,UnitPrice,CustomerID,Country,CustomerEmail\n"
        b"536365,85123A,6,2.55,17850,United Kingdom,customer1@test.com\n"
        b"536365,71053,-3,3.39,17850,United Kingdom,customer1@test.com\n"  # negative quantity
        b"536366,84029G,2,3.39,17850,United Kingdom,invalid-email\n"       # invalid email
        b"536367,22752,,7.65,13047,Germany,customer3@test.com\n"          # missing quantity
        b"536368,22752,5,9999.0,13047,Germany,customer4@test.com\n"       # outlier price
    )
    files = {"file": ("retail_test.csv", csv_content, "text/csv")}
    data = {"name": "Test Retail", "domain": "retail"}

    upload_res = await client.post("/datasets/upload", headers=headers, files=files, data=data)
    assert upload_res.status_code == 201
    upload_data = upload_res.json()
    version_id = upload_data["version"]["id"]

    # 1. Create Analysis
    create_res = await client.post(
        "/analyses",
        headers=headers,
        json={
            "dataset_version_id": version_id,
            "config": {
                "constraints": [{"type": "min_value", "column": "Quantity", "min": 0}],
                "format_rules": {"CustomerEmail": {"pattern": r"^[^@]+@[^@]+\.[^@]+$"}}
            }
        }
    )
    assert create_res.status_code == 201
    analysis_id = create_res.json()["id"]

    # 2. POST /analyses/{id}/profile
    profile_res = await client.post(f"/analyses/{analysis_id}/profile", headers=headers)
    assert profile_res.status_code == 200
    p_data = profile_res.json()
    assert "profile_data" in p_data
    assert p_data["summary_stats"]["row_count"] == 5

    # 3. GET /analyses/{id}/profile
    get_profile_res = await client.get(f"/analyses/{analysis_id}/profile", headers=headers)
    assert get_profile_res.status_code == 200
    assert get_profile_res.json()["id"] == p_data["id"]

    # 4. POST /analyses/{id}/detect
    detect_res = await client.post(f"/analyses/{analysis_id}/detect", headers=headers)
    assert detect_res.status_code == 200
    d_data = detect_res.json()
    assert d_data["status"] == "completed"
    assert d_data["trust_score"] is not None
    assert d_data["score_breakdown"]["checks_executed"] >= 8

    # 5. GET /analyses/{id}/issues
    issues_res = await client.get(f"/analyses/{analysis_id}/issues", headers=headers)
    assert issues_res.status_code == 200
    issues = issues_res.json()
    assert len(issues) >= 3  # Missing quantity, negative quantity, invalid email, outlier price

    # Verify filtering by issue_type
    missing_filter_res = await client.get(
        f"/analyses/{analysis_id}/issues?issue_type=missing_value",
        headers=headers
    )
    assert missing_filter_res.status_code == 200
    missing_issues = missing_filter_res.json()
    assert all(iss["issue_type"] == "missing_value" for iss in missing_issues)
