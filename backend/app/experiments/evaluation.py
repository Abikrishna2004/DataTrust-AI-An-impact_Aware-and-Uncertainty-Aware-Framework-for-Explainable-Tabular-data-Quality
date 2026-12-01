from typing import Any
import numpy as np
import pandas as pd
from scipy import stats


def compute_binary_classification_metrics(
    tp: int, fp: int, fn: int, tn: int
) -> dict[str, float]:
    """Calculate Precision, Recall, F1, and FPR from confusion matrix counts."""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "fpr": float(fpr),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "tn": int(tn),
    }


def compute_detection_metrics(
    ground_truth_matrix: np.ndarray,
    predicted_matrix: np.ndarray,
) -> dict[str, float]:
    """
    Compute cell-level error detection metrics (Section 4.1 of EXPERIMENT_PROTOCOL.md).

    Args:
        ground_truth_matrix: Binary 2D array (N x D) where 1 indicates true error, 0 indicates clean.
        predicted_matrix: Binary 2D array (N x D) where 1 indicates detected error, 0 indicates passed.

    Returns:
        dict with precision, recall, f1, fpr, and confusion counts.
    """
    gt_bool = ground_truth_matrix.astype(bool)
    pred_bool = predicted_matrix.astype(bool)

    tp = int(np.sum(pred_bool & gt_bool))
    fp = int(np.sum(pred_bool & ~gt_bool))
    fn = int(np.sum(~pred_bool & gt_bool))
    tn = int(np.sum(~pred_bool & ~gt_bool))

    return compute_binary_classification_metrics(tp, fp, fn, tn)


def compute_detection_metrics_per_type(
    ground_truth_log: pd.DataFrame,
    predicted_detections: list[tuple[int, str]] | set[tuple[int, str]],
    total_cells: int,
) -> dict[str, dict[str, float]]:
    """
    Compute cell-level detection metrics partitioned per error type.

    Args:
        ground_truth_log: Ground truth DataFrame with columns ['row_index', 'column_name', 'error_type'].
        predicted_detections: Set of detected cell coordinates (row_index, column_name).
        total_cells: Total cell count (N * D) in the dataset.
    """
    pred_set = set(predicted_detections)
    results: dict[str, dict[str, float]] = {}

    grouped = ground_truth_log.groupby("error_type")
    for err_type, group in grouped:
        gt_type_cells = set(zip(group["row_index"], group["column_name"]))

        tp = len(pred_set & gt_type_cells)
        fn = len(gt_type_cells - pred_set)
        # FP for this specific type among cells not in this ground truth type
        fp = len(pred_set - gt_type_cells)
        tn = total_cells - tp - fp - fn

        results[str(err_type)] = compute_binary_classification_metrics(tp, fp, fn, tn)

    return results


def compute_pair_metrics(
    ground_truth_pairs: set[tuple[int, int]],
    predicted_pairs: set[tuple[int, int]],
) -> dict[str, float]:
    """
    Compute pair-level precision, recall, and F1 for duplicate entity resolution.
    Pairs are normalized unordered pairs (min(i, j), max(i, j)).
    """
    norm_gt = {tuple(sorted(p)) for p in ground_truth_pairs if p[0] != p[1]}
    norm_pred = {tuple(sorted(p)) for p in predicted_pairs if p[0] != p[1]}

    tp = len(norm_pred & norm_gt)
    fp = len(norm_pred - norm_gt)
    fn = len(norm_gt - norm_pred)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
    }


def compute_repair_metrics(
    ground_truth_clean_values: dict[tuple[int, str], Any],
    applied_repairs: dict[tuple[int, str], Any],
    total_true_errors_count: int,
) -> dict[str, float]:
    """
    Compute error repair metrics (Section 4.2 of EXPERIMENT_PROTOCOL.md).

    Args:
        ground_truth_clean_values: Map of (row, col) -> true clean value v*(u).
        applied_repairs: Map of (row, col) -> proposed/applied repair value v_hat(u).
        total_true_errors_count: Total true corrupted cells |U_errors| in the dataset.

    Returns:
        - repair_precision (P_rep): Correct repairs / total applied repairs.
        - repair_recall (R_rep): Correct repairs / total true errors.
        - false_modification_rate (FMR): Incorrect repairs / total applied repairs.
    """
    n_repaired = len(applied_repairs)
    if n_repaired == 0:
        return {
            "repair_precision": 0.0,
            "repair_recall": 0.0,
            "false_modification_rate": 0.0,
            "total_repaired": 0,
            "correct_repairs": 0,
            "incorrect_repairs": 0,
        }

    correct_repairs = 0
    incorrect_repairs = 0

    for coord, candidate_val in applied_repairs.items():
        true_val = ground_truth_clean_values.get(coord)
        # Compare equality considering numeric and string representations
        is_match = False
        if true_val == candidate_val:
            is_match = True
        elif pd.isna(true_val) and pd.isna(candidate_val):
            is_match = True
        else:
            try:
                # Attempt float numeric comparison
                if np.isclose(float(true_val), float(candidate_val), rtol=1e-5):
                    is_match = True
            except (ValueError, TypeError):
                # String comparison
                if str(true_val).strip() == str(candidate_val).strip():
                    is_match = True

        if is_match:
            correct_repairs += 1
        else:
            incorrect_repairs += 1

    p_rep = correct_repairs / n_repaired
    r_rep = (correct_repairs / total_true_errors_count) if total_true_errors_count > 0 else 0.0
    fmr = incorrect_repairs / n_repaired

    return {
        "repair_precision": float(p_rep),
        "repair_recall": float(r_rep),
        "false_modification_rate": float(fmr),
        "total_repaired": int(n_repaired),
        "correct_repairs": int(correct_repairs),
        "incorrect_repairs": int(incorrect_repairs),
    }


def compute_ranking_metrics(
    ground_truth_impacts: list[float] | np.ndarray,
    predicted_scores: list[float] | np.ndarray,
    k_values: list[int] | None = None,
) -> dict[str, float]:
    """
    Compute issue prioritization ranking metrics (Section 4.3 of EXPERIMENT_PROTOCOL.md):
        - Kendall's tau (rank concordance)
        - Spearman's rho (rank correlation)
        - NDCG@k (Normalized Discounted Cumulative Gain)
        - Top-k Precision (P@k)
        - Regret@k (Cumulative impact deficit)
    """
    gt = np.asarray(ground_truth_impacts, dtype=float)
    pred = np.asarray(predicted_scores, dtype=float)

    if len(gt) != len(pred):
        raise ValueError(f"Length mismatch: gt ({len(gt)}) vs pred ({len(pred)})")

    n = len(gt)
    if n < 2:
        return {
            "kendall_tau": 1.0,
            "spearman_rho": 1.0,
            "ndcg@10": 1.0,
            "top_k_precision@10": 1.0,
            "regret@10": 0.0,
        }

    # 1. Kendall's Tau and Spearman's Rho
    tau, _ = stats.kendalltau(pred, gt)
    rho, _ = stats.spearmanr(pred, gt)

    metrics: dict[str, float] = {
        "kendall_tau": float(tau) if not np.isnan(tau) else 0.0,
        "spearman_rho": float(rho) if not np.isnan(rho) else 0.0,
    }

    # Sorted indices descending
    pred_order = np.argsort(-pred)
    gt_order = np.argsort(-gt)

    active_k_values = k_values or [5, 10, 25, 50]
    for k in active_k_values:
        eff_k = min(k, n)
        if eff_k == 0:
            continue

        # DCG@k and IDCG@k
        # DCG@k = sum_{r=1}^k (2^{rel} - 1) / log2(r + 1)
        discounts = np.log2(np.arange(2, eff_k + 2))

        pred_top_k_gt_rel = gt[pred_order[:eff_k]]
        ideal_top_k_gt_rel = gt[gt_order[:eff_k]]

        dcg = float(np.sum((np.power(2.0, pred_top_k_gt_rel) - 1.0) / discounts))
        idcg = float(np.sum((np.power(2.0, ideal_top_k_gt_rel) - 1.0) / discounts))

        ndcg = (dcg / idcg) if idcg > 0 else (1.0 if dcg == 0 else 0.0)

        # Top-k Precision (overlap of top-k sets)
        pred_top_set = set(pred_order[:eff_k])
        gt_top_set = set(gt_order[:eff_k])
        p_at_k = len(pred_top_set & gt_top_set) / eff_k

        # Regret@k = sum(ideal_top_k) - sum(pred_top_k)
        regret = float(np.sum(ideal_top_k_gt_rel) - np.sum(pred_top_k_gt_rel))

        metrics[f"ndcg@{k}"] = float(ndcg)
        metrics[f"top_k_precision@{k}"] = float(p_at_k)
        metrics[f"regret@{k}"] = max(0.0, float(regret))

    return metrics


def compute_calibration_metrics(
    confidences: list[float] | np.ndarray,
    correctness: list[int] | list[bool] | np.ndarray,
    n_bins: int = 10,
) -> dict[str, Any]:
    """
    Compute calibration metrics for repair predictions (Section 4.4 of EXPERIMENT_PROTOCOL.md):
        - Brier Score (BS)
        - Expected Calibration Error (ECE) with M=10 equal-width bins
        - Reliability diagram bin coordinates (bin_centers, bin_accuracies, bin_confidences, bin_counts)
    """
    conf = np.asarray(confidences, dtype=float)
    y = np.asarray(correctness, dtype=float)

    if len(conf) != len(y):
        raise ValueError(f"Length mismatch: conf ({len(conf)}) vs y ({len(y)})")

    n = len(conf)
    if n == 0:
        return {
            "brier_score": 0.0,
            "ece": 0.0,
            "bin_details": [],
        }

    # Brier Score: MSE between predicted confidence and binary label
    brier_score = float(np.mean((conf - y) ** 2))

    # Expected Calibration Error (ECE)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bin_details: list[dict[str, Any]] = []

    for i in range(n_bins):
        low, high = bins[i], bins[i + 1]
        if i == n_bins - 1:
            mask = (conf >= low) & (conf <= high)
        else:
            mask = (conf >= low) & (conf < high)

        bin_count = int(np.sum(mask))
        if bin_count > 0:
            bin_acc = float(np.mean(y[mask]))
            bin_conf = float(np.mean(conf[mask]))
            bin_error = abs(bin_acc - bin_conf)
            ece += (bin_count / n) * bin_error

            bin_details.append({
                "bin_index": i,
                "low": float(low),
                "high": float(high),
                "count": bin_count,
                "accuracy": bin_acc,
                "confidence": bin_conf,
            })
        else:
            bin_details.append({
                "bin_index": i,
                "low": float(low),
                "high": float(high),
                "count": 0,
                "accuracy": 0.0,
                "confidence": (low + high) / 2.0,
            })

    return {
        "brier_score": float(brier_score),
        "ece": float(ece),
        "bin_details": bin_details,
    }


def compute_risk_coverage_curve(
    confidences: list[float] | np.ndarray,
    correctness: list[int] | list[bool] | np.ndarray,
    thresholds: list[float] | np.ndarray | None = None,
) -> dict[str, list[float]]:
    """
    Compute coverage-versus-accuracy curve across abstention confidence thresholds.
    """
    conf = np.asarray(confidences, dtype=float)
    y = np.asarray(correctness, dtype=float)

    thresh_arr = (
        np.asarray(thresholds, dtype=float)
        if thresholds is not None
        else np.linspace(0.0, 1.0, 21)
    )

    n = len(conf)
    coverages: list[float] = []
    accuracies: list[float] = []

    for t in thresh_arr:
        mask = conf >= t
        count = int(np.sum(mask))
        if count > 0:
            cov = count / n
            acc = float(np.mean(y[mask]))
        else:
            cov = 0.0
            acc = 1.0  # Null risk when fully abstaining

        coverages.append(float(cov))
        accuracies.append(float(acc))

    return {
        "thresholds": [float(t) for t in thresh_arr],
        "coverage": coverages,
        "accuracy": accuracies,
    }
