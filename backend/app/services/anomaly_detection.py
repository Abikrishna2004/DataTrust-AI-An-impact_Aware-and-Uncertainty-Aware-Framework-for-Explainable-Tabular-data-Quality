"""Anomaly and outlier detection using frozen algorithms:
- IQR (Interquartile Range)
- Isolation Forest
MANDATORY SCIENTIFIC RULE: Outliers are labeled "unusual", NEVER "incorrect" or auto-deleted.
"""
from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def detect_iqr_outliers(
    df: pd.DataFrame,
    numeric_columns: list[str] | None = None,
    iqr_multiplier: float = 1.5
) -> list[dict[str, Any]]:
    """Detect univariate numeric outliers using the Interquartile Range (IQR).
    
    All detected points are explicitly designated with classification "unusual",
    adhering strictly to Scientific Rule 2.
    """
    issues: list[dict[str, Any]] = []
    
    if df.empty:
        return issues
        
    if not numeric_columns:
        numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
        
    for col in numeric_columns:
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(series) < 4:
            continue
            
        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = q3 - q1
        
        if iqr == 0:
            continue
            
        lower_bound = q1 - (iqr_multiplier * iqr)
        upper_bound = q3 + (iqr_multiplier * iqr)
        
        outliers_mask = (series < lower_bound) | (series > upper_bound)
        outlier_indices = series[outliers_mask].index.tolist()
        
        for idx in outlier_indices:
            val = series.loc[idx]
            severity = "low"
            # If extreme (> 3.0 * IQR), medium severity
            if val < (q1 - 3.0 * iqr) or val > (q3 + 3.0 * iqr):
                severity = "medium"
                
            issues.append({
                "issue_unit": "cell",
                "issue_type": "numerical_anomaly",
                "column_name": col,
                "row_index": int(idx),
                "column_index": int(df.columns.get_loc(col)),
                "severity": severity,
                "impact_score": 0.4 if severity == "medium" else 0.2,
                "evidence": {
                    "algorithm": "iqr_outlier",
                    "classification": "unusual",  # Mandatory label per Scientific Rule 2
                    "note": "Flagged as statistically unusual based on IQR. Outliers are unusual observations, not validated errors.",
                    "value": float(val),
                    "q1": round(q1, 4),
                    "q3": round(q3, 4),
                    "iqr": round(iqr, 4),
                    "lower_bound": round(lower_bound, 4),
                    "upper_bound": round(upper_bound, 4),
                },
                "status": "open"
            })
            
    return issues


def detect_isolation_forest_outliers(
    df: pd.DataFrame,
    numeric_columns: list[str] | None = None,
    contamination: float | str = "auto",
    random_state: int = 42
) -> list[dict[str, Any]]:
    """Detect multivariate anomalies using Isolation Forest.
    
    All detected records are explicitly designated with classification "unusual",
    adhering strictly to Scientific Rule 2.
    """
    issues: list[dict[str, Any]] = []
    
    if df.empty or len(df) < 10:
        return issues
        
    if not numeric_columns:
        numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
        
    if len(numeric_columns) < 2:
        # Isolation Forest is primarily for multivariate anomalies; fallback to available if 1
        if len(numeric_columns) == 0:
            return issues

    # Prepare data with median imputation for fitting
    sub_df = df[numeric_columns].apply(pd.to_numeric, errors="coerce")
    complete_sub_df = sub_df.fillna(sub_df.median())
    
    if complete_sub_df.empty or complete_sub_df.shape[1] == 0:
        return issues

    try:
        iso = IsolationForest(
            contamination=contamination,
            random_state=random_state,
            n_estimators=100
        )
        preds = iso.fit_predict(complete_sub_df)
        scores = iso.decision_function(complete_sub_df)
        
        # -1 indicates anomaly in Isolation Forest
        anomaly_mask = (preds == -1)
        anomaly_indices = complete_sub_df[anomaly_mask].index.tolist()
        
        for idx in anomaly_indices:
            anomaly_score = float(scores[complete_sub_df.index.get_loc(idx)])
            issues.append({
                "issue_unit": "row",
                "issue_type": "multivariate_anomaly",
                "column_name": None,
                "row_index": int(idx),
                "column_index": None,
                "severity": "medium",
                "impact_score": round(max(0.1, min(0.9, -anomaly_score)), 3),
                "evidence": {
                    "algorithm": "isolation_forest",
                    "classification": "unusual",  # Mandatory label per Scientific Rule 2
                    "note": "Multivariate unusual pattern detected by isolation tree ensemble.",
                    "anomaly_score": round(anomaly_score, 4),
                    "features_evaluated": numeric_columns,
                    "row_values": {c: float(sub_df.loc[idx, c]) if pd.notna(sub_df.loc[idx, c]) else None for c in numeric_columns}
                },
                "status": "open"
            })
    except Exception:
        # In case of degenerate variance or single unique values
        pass
        
    return issues
