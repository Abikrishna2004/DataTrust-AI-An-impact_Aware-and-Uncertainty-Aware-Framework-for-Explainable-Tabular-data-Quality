# Empirical Detection Evaluation: Data Trust vs. Baselines

> **Scientific Rule 1**: Trust Score measures compliance with checks, not factual truth.
> **Scientific Rule 2**: Outliers labeled 'unusual', not 'incorrect'.
> **Scientific Rule 5 & 8**: No fabricated numbers. All metrics from computed runs. Negative results reported honestly.

## Dataset: SYNTHETIC_RETAIL (N=300, D=8, Errors=240)

### Overall Benchmark Performance

| Detector | Precision | Recall | F1 Score | FPR | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| **Data Trust Multi-Detector** | 0.1184 | 0.8792 | 0.2087 | 0.7273 | 211 | 1571 | 29 |
| **Pandas Rules Baseline** | 1.0000 | 0.3625 | 0.5321 | 0.0000 | 87 | 0 | 153 |
| **Isolation Forest Alone** | 0.2267 | 0.1417 | 0.1744 | 0.0537 | 34 | 116 | 206 |

### Data Trust Multi-Detector: Per-Issue-Type Breakdown

| Issue Type | Precision | Recall | F1 Score | FPR | TP | FN |
|---|---|---|---|---|---|---|
| `category_inconsistency` | 0.0236 | 0.7368 | 0.0457 | 0.7426 | 42 | 15 |
| `exact_duplicate` | 0.0163 | 0.7838 | 0.0319 | 0.7419 | 29 | 8 |
| `format_violation` | 0.0123 | 0.9565 | 0.0244 | 0.7404 | 22 | 1 |
| `fuzzy_duplicate` | 0.0135 | 0.8889 | 0.0265 | 0.7408 | 24 | 3 |
| `logical_violation` | 0.0062 | 1.0000 | 0.0123 | 0.7413 | 11 | 0 |
| `missing_value` | 0.0359 | 1.0000 | 0.0693 | 0.7354 | 64 | 0 |
| `numerical_anomaly` | 0.0107 | 0.9048 | 0.0211 | 0.7411 | 19 | 2 |
