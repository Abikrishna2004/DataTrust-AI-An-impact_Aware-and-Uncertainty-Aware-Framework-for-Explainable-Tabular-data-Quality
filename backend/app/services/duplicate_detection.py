"""Duplicate detection module using frozen algorithms.
- Exact duplicates: Pandas / SHA-256 row hashing.
- Fuzzy duplicates: RapidFuzz with blocking (prefix blocking on key text columns).
Explicitly discloses blocking strategy and recall trade-off.
"""
from __future__ import annotations

import hashlib
from typing import Any
import pandas as pd
from rapidfuzz import fuzz


def detect_exact_duplicates(df: pd.DataFrame) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Detect exact duplicate rows across all columns or subsets.
    
    Returns:
        tuple of (duplicate_clusters, quality_issues)
    """
    issues: list[dict[str, Any]] = []
    clusters: list[dict[str, Any]] = []
    
    if df.empty or len(df) < 2:
        return clusters, issues

    # Identify duplicate rows
    # Convert all columns to string representation for stable row hashing
    row_strings = df.astype(str).apply(lambda row: "||".join(row.values), axis=1)
    duplicated_mask = row_strings.duplicated(keep=False)
    
    if not duplicated_mask.any():
        return clusters, issues

    # Group duplicate indices
    grouped = df[duplicated_mask].groupby(row_strings[duplicated_mask])
    
    for cluster_idx, (hash_key, group) in enumerate(grouped):
        indices = group.index.tolist()
        cluster_id_str = f"exact_cluster_{cluster_idx + 1}"
        
        clusters.append({
            "cluster_label": cluster_id_str,
            "record_indices": indices,
            "similarity_score": 1.0,
            "status": "pending_review",
            "evidence": {
                "algorithm": "exact_hash",
                "row_count": len(indices),
                "matched_hash": hashlib.sha256(hash_key.encode("utf-8")).hexdigest()[:16],
            }
        })
        
        # Create an issue for each duplicate record (beyond the first occurrence)
        for row_idx in indices[1:]:
            issues.append({
                "issue_unit": "row",
                "issue_type": "exact_duplicate",
                "column_name": None,
                "row_index": int(row_idx),
                "column_index": None,
                "severity": "medium",
                "impact_score": 0.5,
                "evidence": {
                    "algorithm": "exact_hash",
                    "duplicate_of_row": int(indices[0]),
                    "cluster_label": cluster_id_str,
                    "similarity": 1.0,
                },
                "status": "open"
            })
            
    return clusters, issues


def detect_fuzzy_duplicates(
    df: pd.DataFrame,
    text_columns: list[str] | None = None,
    similarity_threshold: float = 85.0,
    prefix_length: int = 3
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    """Detect fuzzy duplicate records using RapidFuzz with prefix blocking.
    
    Blocking Strategy:
    - Normalizes composite text of specified string columns (lowercase, stripped).
    - Blocks records into buckets sharing the first `prefix_length` characters.
    - Only compares pairs within the same block bucket.
    
    Recall Trade-Off:
    - Reduces pairwise comparison complexity from O(N^2) to O(sum(B_i^2)).
    - Trade-off: Pairs whose leading characters differ due to typographical errors,
      prefixes, or missing initial characters will NOT be compared (false negatives).
      
    Returns:
        tuple of (duplicate_clusters, quality_issues, disclosure_metadata)
    """
    disclosure = {
        "blocking_strategy": f"prefix_{prefix_length}_char",
        "similarity_threshold": similarity_threshold,
        "recall_tradeoff": (
            f"Prefix blocking groups records by first {prefix_length} characters of normalized key. "
            f"Reduces O(N^2) pairwise comparisons, but sacrifices recall for records differing in the first "
            f"{prefix_length} characters (e.g. typos, leading honorifics, or omitted prefixes)."
        )
    }
    
    clusters: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    
    if df.empty or len(df) < 2:
        return clusters, issues, disclosure
        
    # Determine text columns if not provided
    if not text_columns:
        text_columns = [col for col in df.columns if df[col].dtype == object or pd.api.types.is_string_dtype(df[col])]
        
    if not text_columns:
        return clusters, issues, disclosure

    # Build normalized search keys
    def make_key(row: pd.Series) -> str:
        vals = [str(row[c]).strip().lower() for c in text_columns if pd.notna(row[c])]
        return " ".join(vals)

    keys = df.apply(make_key, axis=1)
    
    # Prefix blocking
    blocks: dict[str, list[int]] = {}
    for idx, key in keys.items():
        if len(key) < prefix_length:
            block_key = key
        else:
            block_key = key[:prefix_length]
        blocks.setdefault(block_key, []).append(int(idx))
        
    cluster_counter = 0
    assigned_indices: set[int] = set()
    
    for b_key, block_indices in blocks.items():
        if len(block_indices) < 2:
            continue
            
        n_block = len(block_indices)
        for i in range(n_block):
            idx_a = block_indices[i]
            key_a = keys.loc[idx_a]
            if not key_a:
                continue
                
            matched_group: list[int] = [idx_a]
            sim_scores: list[float] = []
            
            for j in range(i + 1, n_block):
                idx_b = block_indices[j]
                if idx_b in assigned_indices:
                    continue
                key_b = keys.loc[idx_b]
                if not key_b:
                    continue
                    
                # RapidFuzz token_set_ratio or ratio
                score = fuzz.token_sort_ratio(key_a, key_b)
                if score >= similarity_threshold and score < 100.0:  # 100.0 is exact
                    matched_group.append(idx_b)
                    sim_scores.append(score / 100.0)
                    assigned_indices.add(idx_b)
                    
            if len(matched_group) > 1:
                cluster_counter += 1
                c_label = f"fuzzy_cluster_{cluster_counter}"
                avg_sim = float(sum(sim_scores) / len(sim_scores)) if sim_scores else 0.85
                
                clusters.append({
                    "cluster_label": c_label,
                    "record_indices": matched_group,
                    "similarity_score": round(avg_sim, 4),
                    "status": "pending_review",
                    "evidence": {
                        "algorithm": "rapidfuzz_token_sort",
                        "blocking_strategy": disclosure["blocking_strategy"],
                        "columns": text_columns,
                        "record_indices": matched_group,
                    }
                })
                
                for idx_b in matched_group[1:]:
                    issues.append({
                        "issue_unit": "row",
                        "issue_type": "fuzzy_duplicate",
                        "column_name": None,
                        "row_index": int(idx_b),
                        "column_index": None,
                        "severity": "medium",
                        "impact_score": round(avg_sim * 0.6, 3),
                        "evidence": {
                            "algorithm": "rapidfuzz_token_sort",
                            "duplicate_of_row": int(matched_group[0]),
                            "cluster_label": c_label,
                            "similarity": round(avg_sim, 4),
                            "blocking_key": b_key,
                            "disclosure": disclosure["recall_tradeoff"],
                        },
                        "status": "open"
                    })
                    
    return clusters, issues, disclosure
