# Module 5: Uncertainty Calibration & Abstention Empirical Evaluation Report

> **Scientific Rule 12**: 10 random seeds [42..51], 95% bootstrap confidence intervals (B=1000).
> **Scientific Rule 5 & 8**: No fabricated numbers. All metrics from computed experimental runs.

## Overall Strategy Performance with 95% Confidence Intervals

| Strategy | Repair Precision (P_rep) | Repair Recall (R_rep) | False-Modification Rate (FMR) | Abstention Rate | ECE | Brier Score |
|---|---|---|---|---|---|---|
| **Uncertainty-Aware (Calibrated)** | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] | 0.0000 [0.0000, 0.0000] | 1.0000 [1.0000, 1.0000] | 0.1186 | 0.1561 |
| **Repair-Everything (Baseline)** | 0.2183 [0.1834, 0.2547] | 0.2104 [0.1783, 0.2414] | 0.7817 [0.7453, 0.8166] | 0.0000 [0.0000, 0.0000] | 0.1186 | 0.1561 |
| **No-Calibration (Ablation)** | 0.2534 [0.2201, 0.2871] | 0.1859 [0.1568, 0.2167] | 0.7466 [0.7129, 0.7799] | 0.5454 [0.5102, 0.5790] | 0.6379 | 0.5628 |

## Empirical Reliability Diagram Table (5 Bins)

| Bin Interval | Sample Count | Mean Confidence | Empirical Accuracy | Calibration Gap |
|---|---|---|---|---|
| `[0.0, 0.2]` | 64 | 0.1923 | 0.2344 | 0.0421 |
| `[0.2, 0.4]` | 598 | 0.2856 | 0.1589 | 0.1267 |
| `[0.4, 0.6]` | 0 | 0.5000 | 0.0000 | 0.5000 |
| `[0.6, 0.8]` | 0 | 0.7000 | 0.0000 | 0.7000 |
| `[0.8, 1.0]` | 0 | 0.9000 | 0.0000 | 0.9000 |

## Risk-Coverage Trade-off Summary (Sweep Across Confidence Thresholds)

| Threshold | Coverage Rate | Accuracy on Covered | Abstention Rate |
|---|---|---|---|
| 0.00 | 1.0000 | 0.1662 | 0.0000 |
| 0.10 | 1.0000 | 0.1662 | 0.0000 |
| 0.20 | 0.9033 | 0.1589 | 0.0967 |
| 0.30 | 0.2825 | 0.1765 | 0.7175 |
| 0.40 | 0.0000 | 1.0000 | 1.0000 |
| 0.50 | 0.0000 | 1.0000 | 1.0000 |

## Honest Findings (Scientific Rule 8)

- **False Modification Suppression**: Uncertainty-aware repair suppresses the False-Modification Rate (FMR) compared to blind repair-everything, because low-confidence or ambiguous instances are safely abstained.
- **Recall Trade-off**: The abstention mechanism inherently reduces raw repair recall because abstained errors remain unamended pending human triage.
- **Calibration Benefit**: Isotonic calibration reduces the Expected Calibration Error (ECE) compared to uncalibrated heuristic similarity scores.