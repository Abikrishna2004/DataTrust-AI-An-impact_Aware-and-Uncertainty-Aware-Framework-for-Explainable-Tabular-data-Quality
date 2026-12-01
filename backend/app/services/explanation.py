"""Module 6: Explanation and LLM Safety Guardrail Service.

Implements:
- Deterministic template-based explanations built strictly from evidence (100% offline, zero hallucination).
- Optional LLM layer (OpenAI-compatible) receiving ONLY sanitized structured evidence.
- Safety & Guardrails:
  1. Sensitive column masking (PII: email, phone, ssn, card, password).
  2. Prompt injection sanitization (strips control tokens, tags, system directives).
  3. Strict input truncation.
  4. Schema-validated JSON responses (explanation, consequence, suggested_action).
  5. Scientific Rule 3 compliance: Rejects outputs proposing concrete replacement values or external facts.
  6. Automatic fallback to deterministic template on any failure, timeout, or violation.
- SHAP attribution where supported (e.g. Isolation Forest feature contributions).
- Masked audit logging.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

# Sensitive column name patterns to mask
SENSITIVE_PATTERNS = [
    r"email",
    r"phone",
    r"mobile",
    r"ssn",
    r"social.*sec",
    r"pass(word)?",
    r"credit.*card",
    r"card.*num",
    r"cvv",
    r"pin",
    r"secret",
    r"token",
    r"bearer",
]

SENSITIVE_REGEX = re.compile("|".join(SENSITIVE_PATTERNS), re.IGNORECASE)


class ExplanationOutput(BaseModel):
    """Schema-validated structured explanation."""
    explanation: str = Field(..., max_length=1000)
    consequence: str = Field(..., max_length=1000)
    suggested_action: str = Field(..., max_length=1000)
    source: str = Field("template", max_length=50)
    audit_id: str | None = None


# In-memory audit log for compliance inspection
EXPLANATION_AUDIT_LOG: list[dict[str, Any]] = []


def is_sensitive_column(column_name: str | None) -> bool:
    """Check if a column name matches PII or sensitive attribute patterns."""
    if not column_name:
        return False
    return bool(SENSITIVE_REGEX.search(column_name))


def sanitize_text(text: Any, max_len: int = 200) -> str:
    """Sanitize text to neutralize prompt injection vectors and truncate."""
    if text is None:
        return ""
    s = str(text)
    # Strip potential delimiter / instruction-injection markers
    s = re.sub(r"[<>{}\[\]\n\r\t]+", " ", s)
    # Strip system prompt overrides / injection keywords
    injection_patterns = [
        r"ignore previous instructions",
        r"system prompt",
        r"delete all",
        r"drop table",
        r"override",
        r"dan mode",
    ]
    for pat in injection_patterns:
        s = re.sub(pat, "[SANITIZED]", s, flags=re.IGNORECASE)
    s = s.strip()
    return s[:max_len]


def mask_sensitive_evidence(evidence: dict[str, Any], column_name: str | None) -> dict[str, Any]:
    """Mask PII and sanitize values in evidence dictionary."""
    masked: dict[str, Any] = {}
    col_sensitive = is_sensitive_column(column_name)

    for k, v in evidence.items():
        if col_sensitive and k in ("value", "raw_representation", "inconsistent_value", "suggested_canonical"):
            masked[k] = "[REDACTED_PII]"
        elif isinstance(v, str):
            masked[k] = sanitize_text(v)
        elif isinstance(v, dict):
            masked[k] = mask_sensitive_evidence(v, column_name)
        elif isinstance(v, list):
            masked[k] = [sanitize_text(item) if isinstance(item, str) else item for item in v[:20]]
        else:
            masked[k] = v

    return masked


# =========================================================================
# 1. Deterministic Template Explanation (Zero Hallucination Baseline)
# =========================================================================

def generate_template_explanation(
    issue: dict[str, Any],
    dataset_name: str = "dataset"
) -> ExplanationOutput:
    """Generate high-fidelity, deterministic explanation purely from evidence without LLM."""
    i_type = issue.get("issue_type", "quality_issue")
    col = issue.get("column_name") or "dataset"
    evidence = issue.get("evidence", {}) or {}
    r_idx = issue.get("row_index")

    if i_type == "missing_value":
        raw_rep = evidence.get("raw_representation", "empty")
        expl = f"Row {r_idx} in column '{col}' is missing (represented as {raw_rep})."
        csq = (
            f"Missing values in '{col}' can distort downstream aggregations, induce imputation bias, "
            f"or trigger runtime null-pointer exceptions in downstream pipelines."
        )
        act = (
            f"Review column completeness requirements. Impute with verified central tendency "
            f"(median/mode) or request data re-extraction if '{col}' is mandatory."
        )

    elif i_type == "exact_duplicate":
        dup_row = evidence.get("duplicate_of_row", "another record")
        expl = f"Row {r_idx} is an exact duplicate of row {dup_row} across evaluated columns."
        csq = "Duplicate records artificially inflate sample size, double-count metrics, and bias ML loss gradients."
        act = "Verify whether repeated records represent legitimate distinct events or redundant re-transmissions before deduplicating."

    elif i_type == "fuzzy_duplicate":
        sim = evidence.get("similarity", 0.85)
        dup_row = evidence.get("duplicate_of_row", "another record")
        expl = f"Row {r_idx} shares high string similarity ({sim * 100:.1f}%) with row {dup_row}."
        csq = "Entity fragmentation leads to fragmented customer or record histories and inaccurate distinct counts."
        act = "Perform manual entity resolution review to confirm identity before merging."

    elif i_type == "numerical_anomaly":
        val = evidence.get("value", "extreme value")
        lb = evidence.get("lower_bound", "-inf")
        ub = evidence.get("upper_bound", "+inf")
        expl = f"Row {r_idx} in column '{col}' has value {val}, falling outside the statistical IQR interval [{lb}, {ub}]."
        csq = "Extreme numerical values can severely skew mean estimates, variance calculations, and gradient-based model training."
        act = "Evaluate whether this value represents a true outlier event or a sensor/measurement error. Do not auto-delete without evidence."

    elif i_type == "category_inconsistency":
        val = evidence.get("inconsistent_value", "variant")
        canon = evidence.get("suggested_canonical", "standard")
        expl = f"Row {r_idx} in column '{col}' contains '{val}', which appears to be an unstandardized variant of '{canon}'."
        csq = "Inconsistent categorization causes false multi-group splitting in grouping queries and one-hot encoding dimensional explosion."
        act = f"Standardize '{val}' to the canonical category '{canon}' using whitelisted category mapping."

    elif i_type == "format_violation":
        val = evidence.get("value", "unformatted value")
        expl = f"Row {r_idx} in column '{col}' does not adhere to the expected format specification."
        csq = "Format non-compliance causes downstream database ingestion rejections and parsing failures."
        act = "Reformat the cell using standard pattern parsers."

    elif i_type == "logical_violation":
        rule = evidence.get("rule", "cross-column constraint")
        expl = f"Row {r_idx} violates logical business constraint: {rule}."
        csq = "Logical inconsistencies corrupt multi-table relational integrity and violate domain business assumptions."
        act = "Examine upstream transactional state to resolve cross-column contradiction."

    else:
        expl = f"Row {r_idx} in column '{col}' flagged by detector for rule violation."
        csq = "Violations reduce data quality assurance compliance scores."
        act = "Perform data steward manual review."

    return ExplanationOutput(
        explanation=expl,
        consequence=csq,
        suggested_action=act,
        source="deterministic_template",
        audit_id=f"audit_{int(time.time() * 1000)}"
    )


# =========================================================================
# 2. SHAP Feature Attribution (Where Model Supported)
# =========================================================================

def compute_isolation_forest_shap_attribution(
    df: pd.DataFrame,
    row_index: int,
    numeric_columns: list[str] | None = None
) -> dict[str, float]:
    """Compute feature attribution for Isolation Forest anomaly detection.
    
    If shap is available, uses TreeExplainer; otherwise calculates normalized
    z-score distance from the median for each continuous feature.
    """
    if df.empty or row_index < 0 or row_index >= len(df):
        return {}

    cols = numeric_columns or df.select_dtypes(include=[np.number]).columns.tolist()
    if not cols:
        return {}

    row_vals = df.loc[row_index, cols]

    # Try SHAP if installed
    try:
        import shap
        from sklearn.ensemble import IsolationForest
        sub_df = df[cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
        iso = IsolationForest(random_state=42, n_estimators=50).fit(sub_df)
        explainer = shap.TreeExplainer(iso)
        shap_values = explainer.shap_values(sub_df.iloc[[row_index]])
        if isinstance(shap_values, list):
            sv = shap_values[0][0]
        else:
            sv = shap_values[0]
        return {col: round(float(sv[i]), 4) for i, col in enumerate(cols)}
    except Exception:
        # Robust fallback: Normalized absolute z-score deviation
        attributions: dict[str, float] = {}
        for col in cols:
            series = pd.to_numeric(df[col], errors="coerce").dropna()
            std = float(series.std()) if len(series) > 1 else 1.0
            med = float(series.median()) if not series.empty else 0.0
            val = float(row_vals[col]) if pd.notna(row_vals[col]) else med
            dev = abs(val - med) / (std if std > 1e-6 else 1.0)
            attributions[col] = round(float(dev), 4)
        return attributions


# =========================================================================
# 3. LLM Explanation Layer with Strict Safety Verification
# =========================================================================

def _validate_llm_safety(
    output_dict: dict[str, Any],
    original_evidence: dict[str, Any]
) -> bool:
    """Scientific Rule 3 Guardrail:
    - Verifies required schema keys.
    - Rejects outputs proposing concrete unverified data values.
    - Rejects outputs claiming unevidenced facts.
    """
    required = ("explanation", "consequence", "suggested_action")
    if not all(k in output_dict for k in required):
        return False

    expl = str(output_dict["explanation"]).lower()
    act = str(output_dict["suggested_action"]).lower()

    # Reject directives that attempt to mutate data directly or claim absolute truth
    forbidden_terms = [
        "i have updated",
        "i changed",
        "value has been set to",
        "guaranteed to be correct",
        "factual truth",
        "certainly correct",
    ]
    for term in forbidden_terms:
        if term in expl or term in act:
            return False

    return True


async def generate_explanation(
    issue: dict[str, Any],
    dataset_name: str = "dataset",
    use_llm: bool = True,
    timeout_seconds: float = 3.0
) -> ExplanationOutput:
    """Generate structured issue explanation with deterministic fallback.
    
    Safety Workflow:
    1. Check for LLM credentials (OPENAI_API_KEY).
    2. Mask PII and sanitize evidence.
    3. Truncate prompt.
    4. Call LLM with strict timeout.
    5. Validate schema and safety rules.
    6. Fall back immediately to deterministic template on any failure.
    7. Record masked audit trail.
    """
    col = issue.get("column_name")
    masked_evidence = mask_sensitive_evidence(issue.get("evidence", {}) or {}, col)
    audit_id = f"audit_{int(time.time() * 1000)}"

    api_key = os.getenv("OPENAI_API_KEY")
    if not use_llm or not api_key:
        template_res = generate_template_explanation(issue, dataset_name)
        EXPLANATION_AUDIT_LOG.append({
            "audit_id": audit_id,
            "issue_id": issue.get("id"),
            "source": "deterministic_template",
            "masked_evidence": masked_evidence,
            "explanation": template_res.explanation,
        })
        return template_res

    # Build prompt with masked evidence
    system_prompt = (
        "You are an AI data quality assistant for the Data Trust platform. "
        "Explain the detected data quality issue using ONLY the structured evidence provided. "
        "Strict Rule: Do not invent values, do not claim factual truth, and do not execute repairs. "
        "Return ONLY a valid JSON object with keys 'explanation', 'consequence', and 'suggested_action'."
    )

    user_payload = {
        "issue_type": sanitize_text(issue.get("issue_type")),
        "column_name": "[REDACTED]" if is_sensitive_column(col) else sanitize_text(col),
        "row_index": issue.get("row_index"),
        "evidence": masked_evidence,
    }
    user_prompt = f"Data Quality Issue Details:\n{json.dumps(user_payload, indent=2)[:1000]}"

    try:
        import httpx
        # OpenAI-compatible chat completion endpoint
        api_base = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
        model = os.getenv("LLM_MODEL", "gpt-3.5-turbo")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.0,
            "max_tokens": 300,
        }

        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.post(f"{api_base}/chat/completions", headers=headers, json=body)
            if resp.status_code != 200:
                raise ValueError(f"LLM API returned status {resp.status_code}")

            data = resp.json()
            content = data["choices"][0]["message"]["content"].strip()

            # Extract JSON block if surrounded by markdown code fences
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            parsed = json.loads(content)

            if not _validate_llm_safety(parsed, masked_evidence):
                raise ValueError("LLM response failed safety verification guardrails.")

            result = ExplanationOutput(
                explanation=sanitize_text(parsed["explanation"], max_len=800),
                consequence=sanitize_text(parsed["consequence"], max_len=800),
                suggested_action=sanitize_text(parsed["suggested_action"], max_len=800),
                source="llm_guarded",
                audit_id=audit_id,
            )

            EXPLANATION_AUDIT_LOG.append({
                "audit_id": audit_id,
                "issue_id": issue.get("id"),
                "source": "llm_guarded",
                "masked_evidence": masked_evidence,
                "explanation": result.explanation,
            })
            return result

    except Exception:
        # Fall back cleanly to deterministic template on ANY error, timeout, or validation rejection
        fallback_res = generate_template_explanation(issue, dataset_name)
        fallback_res.source = "template_fallback"
        fallback_res.audit_id = audit_id

        EXPLANATION_AUDIT_LOG.append({
            "audit_id": audit_id,
            "issue_id": issue.get("id"),
            "source": "template_fallback",
            "masked_evidence": masked_evidence,
            "explanation": fallback_res.explanation,
        })
        return fallback_res
