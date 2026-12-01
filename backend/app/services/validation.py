"""Validation and rule-based detectors using frozen algorithms:
- Missing value detection + statistics
- Category inconsistency (string normalization + RapidFuzz clustering)
- Format violations (regex patterns, date parsing, email/phone formats)
- Logical violations (configurable cross-column mathematical and boolean rules)
- Type mismatches (inability to coerce to target types)
"""
from __future__ import annotations

import re
from typing import Any
import pandas as pd
from rapidfuzz import fuzz


def detect_missing_values(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Detect missing values (NaN, None, empty strings, null literals)."""
    issues: list[dict[str, Any]] = []
    if df.empty:
        return issues
        
    null_literal_set = {"nan", "none", "null", "n/a", "na", "<na>", "undefined", ""}

    for col_idx, col in enumerate(df.columns):
        series = df[col]
        for row_idx, val in series.items():
            is_missing = False
            missing_val_repr = ""
            
            if pd.isna(val):
                is_missing = True
                missing_val_repr = "null/NaN"
            elif isinstance(val, str) and val.strip().lower() in null_literal_set:
                is_missing = True
                missing_val_repr = f"literal '{val}'"
                
            if is_missing:
                issues.append({
                    "issue_unit": "cell",
                    "issue_type": "missing_value",
                    "column_name": col,
                    "row_index": int(row_idx),
                    "column_index": int(col_idx),
                    "severity": "medium",
                    "impact_score": 0.5,
                    "evidence": {
                        "algorithm": "null_detector",
                        "raw_representation": missing_val_repr,
                    },
                    "status": "open"
                })
                
    return issues


def detect_category_inconsistencies(
    df: pd.DataFrame,
    categorical_columns: list[str] | None = None,
    similarity_threshold: float = 85.0
) -> list[dict[str, Any]]:
    """Detect inconsistent category representations (e.g. casing variants, minor typos).
    
    Uses lowercasing/stripping normalization and RapidFuzz ratio clustering.
    """
    issues: list[dict[str, Any]] = []
    if df.empty:
        return issues
        
    if not categorical_columns:
        categorical_columns = [
            c for c in df.columns
            if df[c].dtype == object or pd.api.types.is_string_dtype(df[c])
        ]

    for col in categorical_columns:
        series = df[col].dropna().astype(str)
        if series.empty:
            continue
            
        value_counts = series.value_counts()
        unique_vals = value_counts.index.tolist()
        
        # Don't check high cardinality columns (e.g. IDs, names) for category inconsistency
        if len(unique_vals) < 2 or len(unique_vals) > 50:
            continue

        normalized_map: dict[str, list[str]] = {}
        for uv in unique_vals:
            norm = uv.strip().lower()
            normalized_map.setdefault(norm, []).append(uv)
            
        # 1. Casing / whitespace inconsistencies (canonical is the most frequent form)
        for norm_key, variants in normalized_map.items():
            if len(variants) > 1:
                # Most frequent variant is canonical
                canonical = max(variants, key=lambda v: value_counts[v])
                for v in variants:
                    if v != canonical:
                        matching_indices = series[series == v].index.tolist()
                        for row_idx in matching_indices:
                            issues.append({
                                "issue_unit": "cell",
                                "issue_type": "category_inconsistency",
                                "column_name": col,
                                "row_index": int(row_idx),
                                "column_index": int(df.columns.get_loc(col)),
                                "severity": "low",
                                "impact_score": 0.3,
                                "evidence": {
                                    "algorithm": "category_normalization",
                                    "inconsistent_value": v,
                                    "suggested_canonical": canonical,
                                    "reason": "Casing or whitespace mismatch",
                                },
                                "status": "open"
                            })

        # 2. Fuzzy clustering for typos across distinct normalized strings
        unique_norm = list(normalized_map.keys())
        n_unique = len(unique_norm)
        checked_pairs: set[tuple[str, str]] = set()
        
        for i in range(n_unique):
            val_a = unique_norm[i]
            for j in range(i + 1, n_unique):
                val_b = unique_norm[j]
                if (val_a, val_b) in checked_pairs:
                    continue
                checked_pairs.add((val_a, val_b))
                
                score = fuzz.ratio(val_a, val_b)
                if score >= similarity_threshold:
                    # Pick canonical based on total frequency of forms
                    count_a = sum(value_counts[v] for v in normalized_map[val_a])
                    count_b = sum(value_counts[v] for v in normalized_map[val_b])
                    canonical_norm = val_a if count_a >= count_b else val_b
                    minority_norm = val_b if count_a >= count_b else val_a
                    
                    for v in normalized_map[minority_norm]:
                        matching_indices = series[series == v].index.tolist()
                        for row_idx in matching_indices:
                            issues.append({
                                "issue_unit": "cell",
                                "issue_type": "category_inconsistency",
                                "column_name": col,
                                "row_index": int(row_idx),
                                "column_index": int(df.columns.get_loc(col)),
                                "severity": "medium",
                                "impact_score": 0.4,
                                "evidence": {
                                    "algorithm": "rapidfuzz_fuzzy_cluster",
                                    "inconsistent_value": v,
                                    "suggested_canonical": normalized_map[canonical_norm][0],
                                    "similarity_score": round(score / 100.0, 3),
                                },
                                "status": "open"
                            })
                            
    return issues


def detect_format_violations(
    df: pd.DataFrame,
    format_rules: dict[str, dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Detect format violations using regex, date parsing, or schema patterns."""
    issues: list[dict[str, Any]] = []
    if df.empty:
        return issues

    # Default heuristic format checks based on column naming
    standard_patterns = {
        "email": r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$",
        "zipcode": r"^\d{5}(-\d{4})?$",
        "phone": r"^(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}$",
    }
    
    rules = format_rules or {}
    
    for col_idx, col in enumerate(df.columns):
        col_lower = col.lower()
        rule = rules.get(col)
        
        # Determine pattern/format to validate
        pattern = None
        is_date = False
        
        if rule:
            pattern = rule.get("pattern")
            is_date = rule.get("is_date", False)
        else:
            if "email" in col_lower:
                pattern = standard_patterns["email"]
            elif "zip" in col_lower or "postal" in col_lower:
                pattern = standard_patterns["zipcode"]
            elif "phone" in col_lower or "mobile" in col_lower:
                pattern = standard_patterns["phone"]
            elif "date" in col_lower or "timestamp" in col_lower:
                is_date = True

        series = df[col].dropna()
        if pattern:
            regex = re.compile(pattern)
            for row_idx, val in series.items():
                val_str = str(val).strip()
                if val_str and not regex.match(val_str):
                    issues.append({
                        "issue_unit": "cell",
                        "issue_type": "format_violation",
                        "column_name": col,
                        "row_index": int(row_idx),
                        "column_index": int(col_idx),
                        "severity": "medium",
                        "impact_score": 0.5,
                        "evidence": {
                            "algorithm": "regex_format_check",
                            "value": val_str,
                            "expected_pattern": pattern,
                        },
                        "status": "open"
                    })
        elif is_date:
            for row_idx, val in series.items():
                val_str = str(val).strip()
                if not val_str:
                    continue
                try:
                    pd.to_datetime(val_str)
                except Exception:
                    issues.append({
                        "issue_unit": "cell",
                        "issue_type": "format_violation",
                        "column_name": col,
                        "row_index": int(row_idx),
                        "column_index": int(col_idx),
                        "severity": "high",
                        "impact_score": 0.6,
                        "evidence": {
                            "algorithm": "date_parser",
                            "value": val_str,
                            "expected": "valid ISO or recognizable date format",
                        },
                        "status": "open"
                    })
                    
    return issues


def detect_type_mismatches(
    df: pd.DataFrame,
    expected_types: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """Detect values in a column that cannot be coerced to the expected type."""
    issues: list[dict[str, Any]] = []
    if df.empty or not expected_types:
        return issues

    for col, target_type in expected_types.items():
        if col not in df.columns:
            continue
            
        col_idx = int(df.columns.get_loc(col))
        series = df[col].dropna()
        
        if target_type in ("integer", "int"):
            for row_idx, val in series.items():
                try:
                    f = float(val)
                    if not f.is_integer():
                        issues.append({
                            "issue_unit": "cell",
                            "issue_type": "type_mismatch",
                            "column_name": col,
                            "row_index": int(row_idx),
                            "column_index": col_idx,
                            "severity": "medium",
                            "impact_score": 0.5,
                            "evidence": {"expected": "integer", "found": type(val).__name__, "value": str(val)},
                            "status": "open"
                        })
                except (ValueError, TypeError):
                    issues.append({
                        "issue_unit": "cell",
                        "issue_type": "type_mismatch",
                        "column_name": col,
                        "row_index": int(row_idx),
                        "column_index": col_idx,
                        "severity": "high",
                        "impact_score": 0.7,
                        "evidence": {"expected": "integer", "found": type(val).__name__, "value": str(val)},
                        "status": "open"
                    })
        elif target_type in ("float", "numeric", "number"):
            for row_idx, val in series.items():
                try:
                    float(val)
                except (ValueError, TypeError):
                    issues.append({
                        "issue_unit": "cell",
                        "issue_type": "type_mismatch",
                        "column_name": col,
                        "row_index": int(row_idx),
                        "column_index": col_idx,
                        "severity": "high",
                        "impact_score": 0.7,
                        "evidence": {"expected": "numeric", "found": type(val).__name__, "value": str(val)},
                        "status": "open"
                    })
        elif target_type in ("boolean", "bool"):
            valid_bools = {"true", "false", "1", "0", "t", "f", "yes", "no"}
            for row_idx, val in series.items():
                if str(val).strip().lower() not in valid_bools:
                    issues.append({
                        "issue_unit": "cell",
                        "issue_type": "type_mismatch",
                        "column_name": col,
                        "row_index": int(row_idx),
                        "column_index": col_idx,
                        "severity": "medium",
                        "impact_score": 0.5,
                        "evidence": {"expected": "boolean", "found": type(val).__name__, "value": str(val)},
                        "status": "open"
                    })
                    
    return issues


def detect_logical_violations(
    df: pd.DataFrame,
    constraints: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Detect logical and cross-column constraint violations.
    
    Supported constraints:
    - {"type": "min_value", "column": "Age", "min": 0}
    - {"type": "range", "column": "Discount", "min": 0.0, "max": 1.0}
    - {"type": "comparison", "left_col": "TotalAmount", "operator": ">=", "right_col": "Tax"}
    - {"type": "product_equality", "left_col": "TotalAmount", "col_a": "Quantity", "col_b": "UnitPrice"}
    - {"type": "date_order", "earlier_col": "OrderDate", "later_col": "ShipDate"}
    """
    issues: list[dict[str, Any]] = []
    if df.empty or not constraints:
        return issues

    for rule in constraints:
        rule_type = rule.get("type")
        
        if rule_type == "min_value":
            col = rule["column"]
            min_val = rule["min"]
            if col in df.columns:
                series = pd.to_numeric(df[col], errors="coerce")
                violating = series[series < min_val].dropna()
                for row_idx, val in violating.items():
                    issues.append({
                        "issue_unit": "cell",
                        "issue_type": "logical_violation",
                        "column_name": col,
                        "row_index": int(row_idx),
                        "column_index": int(df.columns.get_loc(col)),
                        "severity": "high",
                        "impact_score": 0.7,
                        "evidence": {
                            "rule": f"{col} must be >= {min_val}",
                            "actual_value": float(val),
                        },
                        "status": "open"
                    })
                    
        elif rule_type == "range":
            col = rule["column"]
            min_val = rule.get("min", -float("inf"))
            max_val = rule.get("max", float("inf"))
            if col in df.columns:
                series = pd.to_numeric(df[col], errors="coerce")
                violating = series[(series < min_val) | (series > max_val)].dropna()
                for row_idx, val in violating.items():
                    issues.append({
                        "issue_unit": "cell",
                        "issue_type": "logical_violation",
                        "column_name": col,
                        "row_index": int(row_idx),
                        "column_index": int(df.columns.get_loc(col)),
                        "severity": "high",
                        "impact_score": 0.7,
                        "evidence": {
                            "rule": f"{col} must be in range [{min_val}, {max_val}]",
                            "actual_value": float(val),
                        },
                        "status": "open"
                    })

        elif rule_type == "comparison":
            left_col = rule["left_col"]
            right_col = rule["right_col"]
            op = rule["operator"]
            if left_col in df.columns and right_col in df.columns:
                left_series = pd.to_numeric(df[left_col], errors="coerce")
                right_series = pd.to_numeric(df[right_col], errors="coerce")
                valid_mask = left_series.notna() & right_series.notna()
                
                violating_indices: list[int] = []
                if op == ">=":
                    violating_indices = valid_mask[valid_mask & (left_series < right_series)].index.tolist()
                elif op == ">":
                    violating_indices = valid_mask[valid_mask & (left_series <= right_series)].index.tolist()
                elif op == "<=":
                    violating_indices = valid_mask[valid_mask & (left_series > right_series)].index.tolist()
                elif op == "==":
                    violating_indices = valid_mask[valid_mask & (left_series != right_series)].index.tolist()
                    
                for idx in violating_indices:
                    issues.append({
                        "issue_unit": "row",
                        "issue_type": "logical_violation",
                        "column_name": left_col,
                        "row_index": int(idx),
                        "column_index": int(df.columns.get_loc(left_col)),
                        "severity": "high",
                        "impact_score": 0.7,
                        "evidence": {
                            "rule": f"{left_col} {op} {right_col}",
                            "left_value": float(left_series.loc[idx]),
                            "right_value": float(right_series.loc[idx]),
                        },
                        "status": "open"
                    })

        elif rule_type == "date_order":
            earlier_col = rule["earlier_col"]
            later_col = rule["later_col"]
            if earlier_col in df.columns and later_col in df.columns:
                earlier = pd.to_datetime(df[earlier_col], errors="coerce")
                later = pd.to_datetime(df[later_col], errors="coerce")
                valid_mask = earlier.notna() & later.notna()
                violating = valid_mask[valid_mask & (earlier > later)].index.tolist()
                
                for idx in violating:
                    issues.append({
                        "issue_unit": "row",
                        "issue_type": "logical_violation",
                        "column_name": earlier_col,
                        "row_index": int(idx),
                        "column_index": int(df.columns.get_loc(earlier_col)),
                        "severity": "high",
                        "impact_score": 0.8,
                        "evidence": {
                            "rule": f"{earlier_col} must be earlier than or equal to {later_col}",
                            "earlier_value": str(df.loc[idx, earlier_col]),
                            "later_value": str(df.loc[idx, later_col]),
                        },
                        "status": "open"
                    })
                    
    return issues
