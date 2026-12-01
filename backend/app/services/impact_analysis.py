"""Module 4: Downstream Impact Analysis Service.

Computes the marginal downstream impact of data quality issues:
- Baseline metrics on original dataset (copy)
- Scenario metric on simulated candidate repair dataset (copy)
- Relative Impact: |m_orig - m_scen| / max(|m_orig|, epsilon) * 100
- Supported metrics: sum, mean, count, distinct_count, and downstream ML model score
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error

SUPPORTED_METRICS = ("sum", "mean", "count", "distinct_count", "ml_model_score")


def compute_aggregate_metric(
    df: pd.DataFrame,
    target_column: str,
    metric_name: str,
    ml_feature_columns: list[str] | None = None
) -> float:
    """Compute specified downstream analytical or ML metric on a DataFrame."""
    if df.empty:
        return 0.0

    m_name = metric_name.lower().strip()

    if m_name == "count":
        return float(len(df[target_column].dropna())) if target_column in df.columns else float(len(df))

    if target_column not in df.columns:
        raise ValueError(f"Target column '{target_column}' not found in dataframe.")

    series = df[target_column]

    if m_name == "distinct_count":
        return float(series.nunique(dropna=True))

    if m_name == "sum":
        numeric_series = pd.to_numeric(series, errors="coerce").fillna(0.0)
        return float(numeric_series.sum())

    if m_name == "mean":
        numeric_series = pd.to_numeric(series, errors="coerce").dropna()
        return float(numeric_series.mean()) if not numeric_series.empty else 0.0

    if m_name == "ml_model_score":
        # Downstream ML surrogate model: Fits Ridge regressor on available numeric features
        # and returns negative MSE (higher is better) or R^2 on target
        features = ml_feature_columns or [c for c in df.columns if c != target_column and pd.api.types.is_numeric_dtype(df[c])]
        if not features:
            numeric_series = pd.to_numeric(series, errors="coerce").dropna()
            return float(numeric_series.mean()) if not numeric_series.empty else 0.0

        x_sub = df[features].apply(pd.to_numeric, errors="coerce").fillna(0.0)
        y_sub = pd.to_numeric(series, errors="coerce").fillna(0.0)

        if len(x_sub) < 5 or x_sub.shape[1] == 0:
            return float(y_sub.mean())

        try:
            model = Ridge(alpha=1.0, random_state=42)
            model.fit(x_sub, y_sub)
            preds = model.predict(x_sub)
            mse = float(mean_squared_error(y_sub, preds))
            # Return negative log-scaled MSE as quality score
            return float(-np.log1p(mse))
        except Exception:
            return float(y_sub.mean())

    raise ValueError(f"Unsupported metric '{metric_name}'. Supported: {SUPPORTED_METRICS}")


def calculate_relative_impact(
    m_orig: float,
    m_scen: float,
    epsilon: float = 1e-6,
    use_percentage: bool = True
) -> float:
    """Calculate Relative Impact between original metric and scenario metric.
    
    Formula: |m_orig - m_scen| / max(|m_orig|, epsilon) * 100
    If percentage is not meaningful (e.g. m_orig near zero), returns absolute difference.
    """
    diff = abs(m_orig - m_scen)
    if not use_percentage or abs(m_orig) < epsilon:
        return float(diff)

    rel = (diff / max(abs(m_orig), epsilon)) * 100.0
    return float(rel)


def estimate_issue_proposed_repair(
    df: pd.DataFrame,
    issue: dict[str, Any]
) -> Any:
    """Derive deterministic whitelisted candidate repair for scenario counterfactual calculation.
    
    Never mutates original data; provides candidate value for copy evaluation.
    """
    col = issue.get("column_name")
    i_type = issue.get("issue_type", "")
    evidence = issue.get("evidence", {}) or {}

    # If evidence provides suggested canonical (e.g. category typo or duplicate)
    if "suggested_canonical" in evidence:
        return evidence["suggested_canonical"]
    if "suggested_value" in evidence:
        return evidence["suggested_value"]

    if not col or col not in df.columns:
        return None

    series = df[col]

    # For missing values or outliers, use median (numeric) or mode (categorical)
    if pd.api.types.is_numeric_dtype(series):
        valid = pd.to_numeric(series, errors="coerce").dropna()
        return float(valid.median()) if not valid.empty else 0.0
    else:
        valid_cat = series.dropna()
        if not valid_cat.empty:
            mode_val = valid_cat.mode()
            return str(mode_val.iloc[0]) if not mode_val.empty else ""
        return ""


def simulate_counterfactual_impact(
    df: pd.DataFrame,
    issues: list[dict[str, Any]],
    target_column: str,
    metric_name: str,
    epsilon: float = 1e-6,
    ml_feature_columns: list[str] | None = None
) -> list[dict[str, Any]]:
    """Compute scenario impact for each issue on an isolated DataFrame COPY.
    
    Guarantees:
    - Original data is strictly immutable.
    - Each issue is simulated independently on a separate copy.
    - Returns structured list with original metric, scenario metric, and relative impact.
    """
    if df.empty:
        return []

    # 1. Compute baseline metric on original copy
    df_orig = df.copy(deep=True)
    m_orig = compute_aggregate_metric(
        df=df_orig,
        target_column=target_column,
        metric_name=metric_name,
        ml_feature_columns=ml_feature_columns
    )

    use_pct = (metric_name.lower().strip() not in ("count", "distinct_count")) and (abs(m_orig) >= epsilon)
    results: list[dict[str, Any]] = []

    for issue in issues:
        r_idx = issue.get("row_index")
        col = issue.get("column_name")
        i_unit = issue.get("issue_unit", "cell")

        # Clone fresh copy for isolated counterfactual scenario
        df_scen = df.copy(deep=True)
        proposed_val = estimate_issue_proposed_repair(df_orig, issue)

        applied = False
        if i_unit == "cell" and col and col in df_scen.columns and r_idx is not None and 0 <= r_idx < len(df_scen):
            df_scen.at[r_idx, col] = proposed_val
            applied = True
        elif i_unit == "row" and r_idx is not None and 0 <= r_idx < len(df_scen):
            # For row-level duplicates, simulate removal or canonicalization
            if issue.get("issue_type") in ("exact_duplicate", "fuzzy_duplicate"):
                df_scen = df_scen.drop(index=r_idx)
                applied = True
            elif col and col in df_scen.columns:
                df_scen.at[r_idx, col] = proposed_val
                applied = True

        if applied:
            m_scen = compute_aggregate_metric(
                df=df_scen,
                target_column=target_column,
                metric_name=metric_name,
                ml_feature_columns=ml_feature_columns
            )
        else:
            m_scen = m_orig

        rel_impact = calculate_relative_impact(m_orig, m_scen, epsilon=epsilon, use_percentage=use_pct)
        abs_impact = abs(m_orig - m_scen)

        results.append({
            "issue_id": issue.get("id"),
            "row_index": r_idx,
            "column_name": col,
            "issue_type": issue.get("issue_type"),
            "target_column": target_column,
            "metric_name": metric_name,
            "baseline_metric": round(m_orig, 6),
            "scenario_metric": round(m_scen, 6),
            "relative_impact": round(rel_impact, 4),
            "absolute_impact": round(abs_impact, 6),
            "is_percentage": use_pct,
            "proposed_value": proposed_val,
        })

    return results
