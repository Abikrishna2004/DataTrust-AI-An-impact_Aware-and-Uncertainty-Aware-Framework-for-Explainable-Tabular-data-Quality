"""Module 5: Uncertainty Calibration and Recommendation Service.

Implements:
- 4 Decision Categories:
  1. 'high' (eligible for approval)
  2. 'medium' (manual review)
  3. 'low' (flag only)
  4. 'insufficient_evidence' (abstain)
- Fuzzy-duplicate feature extraction (similarity score, per-field agreement, blocking key agreement)
- Confidence calibrator (Isotonic Regression or Platt Scaling via Logistic Regression)
  MANDATORY SCIENTIFIC RULE: Trained ONLY on a labeled validation split.
  Without labels, value is explicitly labeled "uncalibrated similarity".
- Whitelisted repair functions generation with uncertainty quantification.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from rapidfuzz import fuzz
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

# Four Decision Categories per Spec
DECISION_CATEGORIES = ("high", "medium", "low", "insufficient_evidence")

DEFAULT_THRESHOLDS = {
    "high": 0.85,    # >= 0.85 -> high (eligible for approval)
    "medium": 0.65,  # >= 0.65 -> medium (manual review)
    "low": 0.40,     # >= 0.40 -> low (flag only)
    # < 0.40 -> insufficient_evidence (abstain)
}


class UncertaintyCalibrator:
    """Confidence Calibrator trained strictly on labeled validation data.
    
    Guarantees:
    - Never touches test data.
    - If untrained, outputs raw similarity tagged 'uncalibrated similarity'.
    """

    def __init__(self, method: str = "isotonic"):
        self.method = method.lower()
        self.is_fitted = False
        self.model: IsotonicRegression | LogisticRegression | None = None

    def fit_validation_split(
        self,
        validation_features: np.ndarray,
        validation_labels: np.ndarray
    ) -> None:
        """Fit calibrator ONLY on a labeled validation split."""
        if len(validation_features) == 0 or len(validation_labels) == 0:
            return

        # Flatten if 1D
        X = np.asarray(validation_features, dtype=float)
        y = np.asarray(validation_labels, dtype=int)

        if len(np.unique(y)) < 2:
            # Cannot fit calibrator if all labels belong to a single class
            return

        if self.method == "platt" or (X.ndim > 1 and X.shape[1] > 1):
            if X.ndim == 1:
                X = X.reshape(-1, 1)
            clf = LogisticRegression(random_state=42, solver="lbfgs")
            clf.fit(X, y)
            self.model = clf
            self.is_fitted = True
        else:
            # 1D Isotonic Regression
            X_1d = X.ravel() if X.ndim > 1 else X
            iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
            iso.fit(X_1d, y)
            self.model = iso
            self.is_fitted = True

    def predict_confidence(self, features: np.ndarray | float) -> tuple[float, str]:
        """Predict calibrated confidence.
        
        Returns:
            (confidence_score, calibration_status)
        """
        if not self.is_fitted or self.model is None:
            # Mandatory rule: label as uncalibrated similarity
            raw_val = float(features[0]) if isinstance(features, (list, np.ndarray)) else float(features)
            clamped = float(np.clip(raw_val, 0.0, 1.0))
            return clamped, "uncalibrated similarity"

        X = np.asarray(features, dtype=float)
        if isinstance(self.model, LogisticRegression):
            if X.ndim == 1:
                X = X.reshape(1, -1) if len(X) == getattr(self.model, "n_features_in_", 1) else X.reshape(-1, 1)
            probs = self.model.predict_proba(X)
            conf = float(probs[0, 1])
        else:
            X_1d = X.ravel() if X.ndim > 1 else np.array([float(X)])
            calibrated = self.model.predict(X_1d)
            conf = float(calibrated[0])

        return float(np.clip(conf, 0.0, 1.0)), f"calibrated_{self.method}"


def extract_fuzzy_duplicate_features(
    row_a: pd.Series,
    row_b: pd.Series,
    compare_columns: list[str] | None = None
) -> dict[str, float]:
    """Extract features for duplicate pair confidence calibration:
    - Overall similarity score
    - Per-field agreement ratio
    - Blocking key exact agreement
    """
    cols = compare_columns or [c for c in row_a.index if c in row_b.index]
    if not cols:
        return {"overall_similarity": 0.0, "field_agreement_ratio": 0.0, "blocking_agreement": 0.0}

    agreed_fields = 0
    sim_scores: list[float] = []

    for c in cols:
        val_a = str(row_a.get(c, "")).strip().lower()
        val_b = str(row_b.get(c, "")).strip().lower()

        if val_a and val_b:
            score = fuzz.ratio(val_a, val_b) / 100.0
            sim_scores.append(score)
            if score >= 0.85:
                agreed_fields += 1
        elif not val_a and not val_b:
            # Both missing
            agreed_fields += 1
            sim_scores.append(1.0)
        else:
            sim_scores.append(0.0)

    overall_sim = float(np.mean(sim_scores)) if sim_scores else 0.0
    field_agreement = float(agreed_fields / len(cols)) if cols else 0.0

    # Blocking key agreement (first 3 chars of composite representation)
    key_a = "".join(str(row_a.get(c, ""))[:3].lower() for c in cols[:2])
    key_b = "".join(str(row_b.get(c, ""))[:3].lower() for c in cols[:2])
    blocking_match = 1.0 if key_a and key_a == key_b else 0.0

    return {
        "overall_similarity": round(overall_sim, 4),
        "field_agreement_ratio": round(field_agreement, 4),
        "blocking_agreement": blocking_match,
    }


def categorize_confidence(
    confidence: float,
    thresholds: dict[str, float] | None = None
) -> tuple[str, bool]:
    """Map confidence to 4 categories:
    - high: eligible for approval
    - medium: manual review
    - low: flag only
    - insufficient_evidence: abstain
    
    Returns:
        (category, abstention_flag)
    """
    th = thresholds or DEFAULT_THRESHOLDS
    t_high = float(th.get("high", 0.85))
    t_med = float(th.get("medium", 0.65))
    t_low = float(th.get("low", 0.40))

    if confidence >= t_high:
        return "high", False
    elif confidence >= t_med:
        return "medium", False
    elif confidence >= t_low:
        return "low", False
    else:
        return "insufficient_evidence", True


def generate_candidate_recommendations(
    df: pd.DataFrame,
    issue: dict[str, Any],
    calibrator: UncertaintyCalibrator | None = None,
    thresholds: dict[str, float] | None = None
) -> list[dict[str, Any]]:
    """Generate whitelisted candidate repairs with calibrated uncertainty for an issue.
    
    Whitelisted repair functions:
    1. 'mode_imputation' (categorical missing)
    2. 'median_imputation' (numerical missing)
    3. 'category_standardization' (casing / fuzzy typos)
    4. 'clip_to_iqr_bound' (numerical outliers)
    5. 'format_regex_cleaning' (format violations)
    6. 'merge_records' (duplicate entities)
    """
    col = issue.get("column_name")
    r_idx = issue.get("row_index")
    i_type = issue.get("issue_type", "")
    evidence = issue.get("evidence", {}) or {}

    recommendations: list[dict[str, Any]] = []

    # 1. Missing Values
    if i_type == "missing_value" and col and col in df.columns:
        series = df[col]
        if pd.api.types.is_numeric_dtype(series):
            clean_series = pd.to_numeric(series, errors="coerce").dropna()
            med_val = float(clean_series.median()) if not clean_series.empty else 0.0

            # Confidence based on variance/dispersion
            iqr = float(clean_series.quantile(0.75) - clean_series.quantile(0.25)) if len(clean_series) > 3 else 1.0
            raw_conf = max(0.40, min(0.85, 1.0 / (1.0 + (iqr / (abs(med_val) + 1.0)))))

            conf, cal_status = (calibrator.predict_confidence(raw_conf) if calibrator else (raw_conf, "uncalibrated similarity"))
            cat, abstain = categorize_confidence(conf, thresholds)

            recommendations.append({
                "whitelisted_function": "median_imputation",
                "candidate_value": {"value": round(med_val, 4)},
                "confidence_score": round(conf, 4),
                "calibration_status": cal_status,
                "category": cat,
                "abstention_flag": abstain,
                "explanation": f"Impute missing numeric cell with column median {med_val:.4f}.",
            })
        else:
            clean_cat = series.dropna()
            mode_val = clean_cat.mode().iloc[0] if not clean_cat.empty else ""
            mode_freq = float((clean_cat == mode_val).mean()) if not clean_cat.empty else 0.5

            raw_conf = max(0.40, min(0.90, mode_freq))
            conf, cal_status = (calibrator.predict_confidence(raw_conf) if calibrator else (raw_conf, "uncalibrated similarity"))
            cat, abstain = categorize_confidence(conf, thresholds)

            recommendations.append({
                "whitelisted_function": "mode_imputation",
                "candidate_value": {"value": str(mode_val)},
                "confidence_score": round(conf, 4),
                "calibration_status": cal_status,
                "category": cat,
                "abstention_flag": abstain,
                "explanation": f"Impute missing categorical cell with predominant mode '{mode_val}'.",
            })

    # 2. Category Inconsistency
    elif i_type == "category_inconsistency":
        canonical = evidence.get("suggested_canonical")
        sim = float(evidence.get("similarity_score", 0.85))
        if canonical:
            conf, cal_status = (calibrator.predict_confidence(sim) if calibrator else (sim, "uncalibrated similarity"))
            cat, abstain = categorize_confidence(conf, thresholds)

            recommendations.append({
                "whitelisted_function": "category_standardization",
                "candidate_value": {"value": str(canonical)},
                "confidence_score": round(conf, 4),
                "calibration_status": cal_status,
                "category": cat,
                "abstention_flag": abstain,
                "explanation": f"Standardize inconsistent categorical value to canonical representation '{canonical}'.",
            })

    # 3. Numerical Outliers (IQR Bound Clipping)
    elif i_type == "numerical_anomaly" and col and col in df.columns:
        val = float(evidence.get("value", 0.0))
        lower = float(evidence.get("lower_bound", val))
        upper = float(evidence.get("upper_bound", val))
        clipped = upper if val > upper else lower

        raw_conf = 0.70
        conf, cal_status = (calibrator.predict_confidence(raw_conf) if calibrator else (raw_conf, "uncalibrated similarity"))
        cat, abstain = categorize_confidence(conf, thresholds)

        recommendations.append({
            "whitelisted_function": "clip_to_iqr_bound",
            "candidate_value": {"value": round(clipped, 4)},
            "confidence_score": round(conf, 4),
            "calibration_status": cal_status,
            "category": cat,
            "abstention_flag": abstain,
            "explanation": f"Clip unusual statistical outlier from {val} to nearest valid IQR bound {clipped:.4f}.",
        })

    # 4. Fuzzy Duplicates (Entity Merging)
    elif "duplicate" in i_type:
        sim = float(evidence.get("similarity", 0.85))
        conf, cal_status = (calibrator.predict_confidence(sim) if calibrator else (sim, "uncalibrated similarity"))
        cat, abstain = categorize_confidence(conf, thresholds)

        recommendations.append({
            "whitelisted_function": "merge_records",
            "candidate_value": {
                "action": "merge",
                "canonical_record_index": evidence.get("duplicate_of_row", 0)
            },
            "confidence_score": round(conf, 4),
            "calibration_status": cal_status,
            "category": cat,
            "abstention_flag": abstain,
            "explanation": f"Merge duplicate record with primary record #{evidence.get('duplicate_of_row')}.",
        })

    # Fallback if no whitelisted function matched
    if not recommendations:
        recommendations.append({
            "whitelisted_function": "manual_inspection",
            "candidate_value": {"action": "review"},
            "confidence_score": 0.20,
            "calibration_status": "uncalibrated similarity",
            "category": "insufficient_evidence",
            "abstention_flag": True,
            "explanation": "Insufficient evidence to generate an automated whitelisted repair candidate. Human triage required.",
        })

    return recommendations
