"""Experimental evaluation package for Data Trust scientific benchmarks."""

from app.experiments.benchmark import generate_synthetic_retail, load_benchmark
from app.experiments.error_injection import ErrorType, inject_errors, revert_errors
from app.experiments.evaluation import (
    compute_calibration_metrics,
    compute_detection_metrics,
    compute_detection_metrics_per_type,
    compute_pair_metrics,
    compute_ranking_metrics,
    compute_repair_metrics,
    compute_risk_coverage_curve,
)
from app.experiments.splits import split_dataset
from app.experiments.tracking import ExperimentTracker

__all__ = [
    "load_benchmark",
    "generate_synthetic_retail",
    "ErrorType",
    "inject_errors",
    "revert_errors",
    "split_dataset",
    "compute_detection_metrics",
    "compute_detection_metrics_per_type",
    "compute_pair_metrics",
    "compute_repair_metrics",
    "compute_ranking_metrics",
    "compute_calibration_metrics",
    "compute_risk_coverage_curve",
    "ExperimentTracker",
]
