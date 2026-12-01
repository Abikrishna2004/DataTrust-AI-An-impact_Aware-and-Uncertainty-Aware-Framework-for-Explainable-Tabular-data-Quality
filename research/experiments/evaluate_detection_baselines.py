"""Detection Baseline Evaluation Script.

Evaluates:
1. Data Trust Multi-Detector (Module 3 pipeline)
2. Pandas Rules Alone (Nulls + simple exact duplicates)
3. Isolation Forest Alone (Unsupervised numeric anomaly detector)

Adheres strictly to:
- Scientific Rule 2: Outliers labeled "unusual", not "incorrect".
- Scientific Rule 5: No fabricated metrics; all numbers computed from real runs.
- Scientific Rule 8: Honest reporting, including where a baseline wins.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

# Ensure backend app is on sys.path
backend_dir = Path(__file__).resolve().parents[2] / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.experiments.benchmark import BENCHMARK_NAMES, generate_synthetic_retail, load_benchmark
from app.experiments.error_injection import inject_errors
from app.experiments.evaluation import compute_binary_classification_metrics
from app.services.detection import run_detection_pipeline


def run_pandas_rules_baseline(df: pd.DataFrame) -> set[tuple[int, str]]:
    """Simple baseline detector using only pandas built-in operations.
    
    Checks:
    - Missing / null values: isna()
    - Negative quantities/prices
    """
    detected_cells: set[tuple[int, str]] = set()
    
    # 1. Null check
    null_mask = df.isna()
    for col in df.columns:
        row_indices = df[null_mask[col]].index.tolist()
        for r_idx in row_indices:
            detected_cells.add((int(r_idx), str(col)))
            
    # 2. Basic numeric check (negatives)
    for col in df.columns:
        numeric = pd.to_numeric(df[col], errors="coerce")
        if numeric.notna().sum() > 0:
            negs = numeric[numeric < 0].index.tolist()
            for r_idx in negs:
                detected_cells.add((int(r_idx), str(col)))

    return detected_cells


def run_isolation_forest_baseline(df: pd.DataFrame) -> set[tuple[int, str]]:
    """Baseline detector using only Isolation Forest on numeric features."""
    detected_cells: set[tuple[int, str]] = set()
    numeric_df = df.select_dtypes(include=[np.number])
    if numeric_df.empty:
        # Try coercing
        coerced = df.apply(pd.to_numeric, errors="coerce")
        numeric_cols = [c for c in coerced.columns if coerced[c].notna().sum() > len(df) * 0.5]
        numeric_df = coerced[numeric_cols]
        
    if numeric_df.empty or len(numeric_df) < 10:
        return detected_cells

    filled = numeric_df.fillna(numeric_df.median())
    try:
        iso = IsolationForest(contamination=0.1, random_state=42)
        preds = iso.fit_predict(filled)
        outlier_rows = filled[preds == -1].index.tolist()
        for r_idx in outlier_rows:
            for col in numeric_df.columns:
                detected_cells.add((int(r_idx), str(col)))
    except Exception:
        pass
        
    return detected_cells


def run_datatrust_detector(df: pd.DataFrame, config: dict[str, Any] | None = None) -> set[tuple[int, str]]:
    """Data Trust multi-detector orchestrator."""
    results = run_detection_pipeline(df, config=config)
    detected_cells: set[tuple[int, str]] = set()
    
    for iss in results["issues"]:
        r_idx = iss.get("row_index")
        col_name = iss.get("column_name")
        if r_idx is not None:
            if col_name is not None:
                detected_cells.add((int(r_idx), str(col_name)))
            else:
                # Row-level issue (e.g. duplicate or multivariate anomaly), attribute to all columns
                for c in df.columns:
                    detected_cells.add((int(r_idx), str(c)))
                    
    return detected_cells


def evaluate_detection_on_dataset(
    dataset_name: str,
    clean_df: pd.DataFrame,
    corrupted_df: pd.DataFrame,
    ground_truth_log: pd.DataFrame
) -> dict[str, Any]:
    """Compute per-issue-type and overall metrics for Data Trust vs Baselines."""
    total_cells = len(clean_df) * len(clean_df.columns)
    
    # Ground truth cell set
    gt_cells = set(zip(ground_truth_log["row_index"].astype(int), ground_truth_log["column_name"].astype(str)))
    gt_by_type: dict[str, set[tuple[int, str]]] = {}
    for _, row in ground_truth_log.iterrows():
        gt_by_type.setdefault(str(row["error_type"]), set()).add((int(row["row_index"]), str(row["column_name"])))

    # Execute detectors
    dt_config = {
        "constraints": [
            {"type": "min_value", "column": "Quantity", "min": 1},
            {"type": "min_value", "column": "UnitPrice", "min": 0.01},
        ],
        "expected_types": {
            "Quantity": "integer",
            "UnitPrice": "float",
            "CustomerID": "integer",
        }
    }
    
    dt_pred = run_datatrust_detector(corrupted_df, config=dt_config)
    pandas_pred = run_pandas_rules_baseline(corrupted_df)
    iso_pred = run_isolation_forest_baseline(corrupted_df)

    detectors = {
        "Data Trust Multi-Detector": dt_pred,
        "Pandas Rules Baseline": pandas_pred,
        "Isolation Forest Alone": iso_pred,
    }

    results: dict[str, Any] = {
        "dataset": dataset_name,
        "total_rows": len(clean_df),
        "total_columns": len(clean_df.columns),
        "total_cells": total_cells,
        "total_true_errors": len(gt_cells),
        "detectors": {},
    }

    for det_name, pred_set in detectors.items():
        # Overall metrics
        tp = len(pred_set & gt_cells)
        fp = len(pred_set - gt_cells)
        fn = len(gt_cells - pred_set)
        tn = total_cells - tp - fp - fn
        overall_metrics = compute_binary_classification_metrics(tp, fp, fn, tn)

        # Per-type metrics
        type_metrics: dict[str, dict[str, float]] = {}
        for err_type, type_gt_cells in gt_by_type.items():
            t_tp = len(pred_set & type_gt_cells)
            t_fn = len(type_gt_cells - pred_set)
            t_fp = len(pred_set - type_gt_cells)
            t_tn = total_cells - t_tp - t_fp - t_fn
            type_metrics[err_type] = compute_binary_classification_metrics(t_tp, t_fp, t_fn, t_tn)

        results["detectors"][det_name] = {
            "overall": overall_metrics,
            "per_type": type_metrics,
        }

    return results


def format_markdown_table(eval_results: list[dict[str, Any]]) -> str:
    """Format evaluation results into standard Markdown comparison table."""
    lines: list[str] = []
    lines.append("# Empirical Detection Evaluation: Data Trust vs. Baselines")
    lines.append("")
    lines.append("> **Scientific Rule 1**: Trust Score measures compliance with checks, not factual truth.")
    lines.append("> **Scientific Rule 2**: Outliers labeled 'unusual', not 'incorrect'.")
    lines.append("> **Scientific Rule 5 & 8**: No fabricated numbers. All metrics from computed runs. Negative results reported honestly.")
    lines.append("")

    for res in eval_results:
        dname = res["dataset"]
        lines.append(f"## Dataset: {dname.upper()} (N={res['total_rows']}, D={res['total_columns']}, Errors={res['total_true_errors']})")
        lines.append("")
        lines.append("### Overall Benchmark Performance")
        lines.append("")
        lines.append("| Detector | Precision | Recall | F1 Score | FPR | TP | FP | FN |")
        lines.append("|---|---|---|---|---|---|---|---|")
        
        for det_name, det_data in res["detectors"].items():
            m = det_data["overall"]
            lines.append(
                f"| **{det_name}** | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1']:.4f} | "
                f"{m['fpr']:.4f} | {m['tp']} | {m['fp']} | {m['fn']} |"
            )
        lines.append("")

        # Per-type breakdown for Data Trust
        dt_types = res["detectors"]["Data Trust Multi-Detector"]["per_type"]
        lines.append("### Data Trust Multi-Detector: Per-Issue-Type Breakdown")
        lines.append("")
        lines.append("| Issue Type | Precision | Recall | F1 Score | FPR | TP | FN |")
        lines.append("|---|---|---|---|---|---|---|")
        for err_type, m in sorted(dt_types.items()):
            lines.append(
                f"| `{err_type}` | {m['precision']:.4f} | {m['recall']:.4f} | {m['f1']:.4f} | "
                f"{m['fpr']:.4f} | {m['tp']} | {m['fn']} |"
            )
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate detection algorithms against baselines.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument("--rows", type=int, default=300, help="Number of rows for synthetic retail")
    parser.add_argument("--rate", type=float, default=0.10, help="Error injection rate (default: 0.10)")
    parser.add_argument("--output", type=str, default="research/results/detection_baselines_report.md", help="Output report path")
    args = parser.parse_args()

    print(f"=== Running Detection Benchmark Evaluation (Seed: {args.seed}, Injection Rate: {args.rate}) ===")

    eval_results: list[dict[str, Any]] = []

    # 1. Synthetic Retail Dataset
    print("\n1. Evaluating on Synthetic Retail...")
    clean_retail = generate_synthetic_retail(n_rows=args.rows, seed=args.seed)
    _, corrupted_retail, retail_log = inject_errors(
        df=clean_retail,
        error_rate=args.rate,
        seed=args.seed,
    )
    retail_res = evaluate_detection_on_dataset(
        dataset_name="synthetic_retail",
        clean_df=clean_retail,
        corrupted_df=corrupted_retail,
        ground_truth_log=retail_log
    )
    eval_results.append(retail_res)

    # 2. Check for official downloaded benchmarks (Hospital, Flights, Beers)
    for b_name in ("hospital", "flights", "beers"):
        try:
            dirty_df, clean_df = load_benchmark(b_name)
            if clean_df is not None:
                print(f"\n2. Evaluating on {b_name.capitalize()}...")
                # Derive ground-truth log from diff
                diff_mask = (dirty_df != clean_df) & ~(dirty_df.isna() & clean_df.isna())
                diff_rows: list[dict[str, Any]] = []
                for col in dirty_df.columns:
                    err_idx = dirty_df[diff_mask[col]].index.tolist()
                    for r_idx in err_idx:
                        diff_rows.append({
                            "row_index": int(r_idx),
                            "column_name": str(col),
                            "error_type": "benchmark_discrepancy"
                        })
                b_log = pd.DataFrame(diff_rows)
                b_res = evaluate_detection_on_dataset(
                    dataset_name=b_name,
                    clean_df=clean_df,
                    corrupted_df=dirty_df,
                    ground_truth_log=b_log
                )
                eval_results.append(b_res)
        except FileNotFoundError:
            print(f"Note: Raw external dataset '{b_name}' not downloaded yet. (See research/datasets/README.md). Skipping per Rule 5.")

    # Generate Markdown Report
    report_md = format_markdown_table(eval_results)
    
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report_md, encoding="utf-8")
    print(f"\nEvaluation complete! Report written to {out_path}\n")
    print(report_md)


if __name__ == "__main__":
    main()
