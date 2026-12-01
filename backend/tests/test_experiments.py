from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from app.experiments.benchmark import generate_synthetic_retail, load_benchmark
from app.experiments.error_injection import ErrorType, inject_errors, revert_errors
from app.experiments.evaluation import (
    compute_binary_classification_metrics,
    compute_calibration_metrics,
    compute_detection_metrics,
    compute_pair_metrics,
    compute_ranking_metrics,
    compute_repair_metrics,
    compute_risk_coverage_curve,
)
from app.experiments.run import run_experiment
from app.experiments.splits import split_dataset
from app.experiments.tracking import ExperimentTracker


def test_synthetic_retail_generator_reproducibility() -> None:
    """Verify synthetic retail generator is deterministic and clean."""
    df1 = generate_synthetic_retail(n_rows=50, seed=42)
    df2 = generate_synthetic_retail(n_rows=50, seed=42)
    df3 = generate_synthetic_retail(n_rows=50, seed=99)

    assert df1.equals(df2)
    assert not df1.equals(df3)
    assert len(df1) == 50
    assert (df1["Quantity"] > 0).all()
    assert (df1["UnitPrice"] > 0).all()
    assert not df1.isna().any().any()


def test_injection_determinism() -> None:
    """Verify error injection is deterministic for a fixed seed and varies across seeds."""
    clean_df = generate_synthetic_retail(n_rows=100, seed=42)

    _, corrupted_a, log_a = inject_errors(clean_df, error_rate=0.10, seed=101)
    _, corrupted_b, log_b = inject_errors(clean_df, error_rate=0.10, seed=101)
    _, corrupted_c, log_c = inject_errors(clean_df, error_rate=0.10, seed=202)

    assert corrupted_a.equals(corrupted_b)
    assert log_a.equals(log_b)
    assert not corrupted_a.equals(corrupted_c)


@pytest.mark.parametrize("rate", [0.05, 0.10, 0.15, 0.20])
def test_ground_truth_log_exact_reproducibility(rate: float) -> None:
    """Verify the ground-truth log exactly reproduces clean data from corrupted data."""
    clean_df = generate_synthetic_retail(n_rows=100, seed=42)

    _, corrupted_df, log_df = inject_errors(clean_df, error_rate=rate, seed=77)
    assert len(log_df) > 0

    restored_df = revert_errors(corrupted_df, log_df, target_dtypes=clean_df.dtypes.to_dict())

    # Every cell must match clean_df
    assert restored_df.equals(clean_df)


def test_benchmark_loader_error_handling() -> None:
    """Verify benchmark loader raises FileNotFoundError pointing to README for un-downloaded data."""
    with pytest.raises(FileNotFoundError) as exc_info:
        load_benchmark("hospital", data_dir="non_existent_dir_for_test")
    assert "research/datasets/README.md" in str(exc_info.value)

    with pytest.raises(ValueError):
        load_benchmark("unsupported_dataset_xyz")


def test_splits_policy_tuple_and_cluster_stratification() -> None:
    """Verify 60/20/20 disjoint splits and entity cluster isolation."""
    # 1. Standard tuple-level split
    df = pd.DataFrame({
        "id": range(100),
        "val": range(100),
        "cluster_id": [i // 5 for i in range(100)],  # 20 clusters of 5
    })

    train, val, test = split_dataset(df, train_ratio=0.6, val_ratio=0.2, test_ratio=0.2, seed=42)
    assert len(train) == 60
    assert len(val) == 20
    assert len(test) == 20

    # Ensure no index overlap
    train_ids = set(train["id"])
    val_ids = set(val["id"])
    test_ids = set(test["id"])
    assert len(train_ids & val_ids) == 0
    assert len(train_ids & test_ids) == 0
    assert len(val_ids & test_ids) == 0

    # 2. Cluster-stratified split
    train_c, val_c, test_c = split_dataset(
        df, train_ratio=0.6, val_ratio=0.2, test_ratio=0.2, seed=42, cluster_col="cluster_id"
    )
    c_train = set(train_c["cluster_id"])
    c_val = set(val_c["cluster_id"])
    c_test = set(test_c["cluster_id"])

    # No cluster can exist in more than one partition (Zero leakage)
    assert len(c_train & c_val) == 0
    assert len(c_train & c_test) == 0
    assert len(c_val & c_test) == 0


def test_toy_detection_metrics() -> None:
    """Verify precision, recall, F1, and FPR on hand-built confusion matrix."""
    gt = np.array([
        [1, 0],
        [1, 1],
    ])
    pred = np.array([
        [1, 0],
        [0, 1],
    ])
    # TP: (0,0), (1,1) -> 2
    # FP: none -> 0
    # FN: (1,0) -> 1
    # TN: (0,1) -> 1
    metrics = compute_detection_metrics(gt, pred)

    assert metrics["tp"] == 2
    assert metrics["fp"] == 0
    assert metrics["fn"] == 1
    assert metrics["tn"] == 1
    assert metrics["precision"] == 1.0
    assert pytest.approx(metrics["recall"], 1e-4) == 2 / 3
    assert pytest.approx(metrics["f1"], 1e-4) == 2 * (1.0 * (2 / 3)) / (1.0 + (2 / 3))
    assert metrics["fpr"] == 0.0


def test_toy_pair_metrics() -> None:
    """Verify duplicate cluster pair metrics on hand-built pairs."""
    gt_pairs = {(1, 2), (2, 3), (1, 3)}
    pred_pairs = {(1, 2), (2, 3), (4, 5)}

    metrics = compute_pair_metrics(gt_pairs, pred_pairs)
    # TP: (1,2), (2,3) = 2
    # FP: (4,5) = 1
    # FN: (1,3) = 1
    assert metrics["tp"] == 2
    assert metrics["fp"] == 1
    assert metrics["fn"] == 1
    assert pytest.approx(metrics["precision"], 1e-4) == 2 / 3
    assert pytest.approx(metrics["recall"], 1e-4) == 2 / 3
    assert pytest.approx(metrics["f1"], 1e-4) == 2 / 3


def test_toy_repair_metrics() -> None:
    """Verify repair precision, recall, and false-modification rate."""
    gt_clean = {
        (0, "A"): "clean_val",
        (1, "B"): 42.0,
        (2, "C"): "correct_status",
    }
    repairs = {
        (0, "A"): "clean_val",  # correct
        (1, "B"): 99.0,         # incorrect
        (2, "C"): "correct_status", # correct
    }
    total_true_errors = 3

    metrics = compute_repair_metrics(gt_clean, repairs, total_true_errors)

    assert metrics["correct_repairs"] == 2
    assert metrics["incorrect_repairs"] == 1
    assert pytest.approx(metrics["repair_precision"], 1e-4) == 2 / 3
    assert pytest.approx(metrics["repair_recall"], 1e-4) == 2 / 3
    assert pytest.approx(metrics["false_modification_rate"], 1e-4) == 1 / 3


def test_toy_ranking_metrics() -> None:
    """Verify ranking metrics (Kendall tau, Spearman rho, NDCG@k, Regret@k)."""
    gt_impacts = [5.0, 4.0, 3.0, 2.0, 1.0]

    # Perfect ranking
    pred_perfect = [50.0, 40.0, 30.0, 20.0, 10.0]
    metrics_perfect = compute_ranking_metrics(gt_impacts, pred_perfect, k_values=[3, 5])
    assert pytest.approx(metrics_perfect["kendall_tau"], 1e-5) == 1.0
    assert pytest.approx(metrics_perfect["spearman_rho"], 1e-5) == 1.0
    assert pytest.approx(metrics_perfect["ndcg@3"], 1e-5) == 1.0
    assert pytest.approx(metrics_perfect["ndcg@5"], 1e-5) == 1.0
    assert metrics_perfect["regret@3"] == 0.0
    assert metrics_perfect["top_k_precision@3"] == 1.0

    # Inverted ranking
    pred_inverted = [1.0, 2.0, 3.0, 4.0, 5.0]
    metrics_inv = compute_ranking_metrics(gt_impacts, pred_inverted, k_values=[3, 5])
    assert pytest.approx(metrics_inv["kendall_tau"], 1e-5) == -1.0
    assert pytest.approx(metrics_inv["spearman_rho"], 1e-5) == -1.0
    assert metrics_inv["ndcg@3"] < 1.0
    assert metrics_inv["regret@3"] > 0.0


def test_toy_calibration_metrics() -> None:
    """Verify Brier score and Expected Calibration Error (ECE) on analytical distribution."""
    # 5 samples with confidence 0.8, 4 correct (accuracy = 0.8 -> error = 0)
    # 5 samples with confidence 0.2, 1 correct (accuracy = 0.2 -> error = 0)
    conf = [0.8] * 5 + [0.2] * 5
    y = [1, 1, 1, 1, 0] + [1, 0, 0, 0, 0]

    calib = compute_calibration_metrics(conf, y, n_bins=10)

    # ECE must be exactly 0.0 because bin accuracy matches bin confidence
    assert pytest.approx(calib["ece"], 1e-5) == 0.0

    # Brier score calculation:
    # 4 * (0.8 - 1)^2 + 1 * (0.8 - 0)^2 + 1 * (0.2 - 1)^2 + 4 * (0.2 - 0)^2
    # = 4 * 0.04 + 0.64 + 0.64 + 4 * 0.04 = 0.16 + 0.64 + 0.64 + 0.16 = 1.6
    # Mean = 1.6 / 10 = 0.16
    assert pytest.approx(calib["brier_score"], 1e-5) == 0.16


def test_tracking_manifest_generation(tmp_path: Path) -> None:
    """Verify ExperimentTracker writes manifest.json with required fields."""
    tracker = ExperimentTracker(run_id="test_run_01", results_dir=tmp_path)
    tracker.start_run(config={"seed": 42, "model": "test"}, seed=42)
    tracker.log_metrics({"f1": 0.85, "ece": 0.03})
    manifest = tracker.finish_run()

    assert manifest["run_id"] == "test_run_01"
    assert manifest["status"] == "COMPLETED"
    assert manifest["seed"] == 42
    assert "python" in manifest["library_versions"]
    assert "pandas" in manifest["library_versions"]
    assert manifest["metrics"]["f1"] == 0.85
    assert (tmp_path / "test_run_01" / "manifest.json").exists()


def test_cli_runner_demo_config() -> None:
    """Verify running the CLI experiment runner with the demo config."""
    demo_config = Path("research/experiments/demo_experiment.yaml")
    manifest = run_experiment(demo_config)

    assert manifest["status"] == "COMPLETED"
    assert "detection_f1" in manifest["metrics"]
    assert "ranking_ndcg@5" in manifest["metrics"]
    assert "calibration_ece" in manifest["metrics"]
