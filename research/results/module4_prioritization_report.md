# Module 4: Issue Prioritization Empirical Evaluation Report

> **Scientific Rule 5 & 8**: No fabricated metrics. Every number computed from experimental runs.
> **Protocol**: 10 random seeds, 3 error injection rates, Wilcoxon signed-rank tests + Holm correction.

## Overall Strategy Performance (Aggregated Across All Runs)

| Strategy | Mean NDCG@10 | Mean Spearman rho | Mean Regret@10 | Mean P@10 |
|---|---|---|---|---|
| **Impact-Aware** | 0.0333 +/- 0.1826 | 0.1458 +/- 0.0637 | 16.5473 +/- 12.3412 | 0.0000 |
| **Severity-Based** | 0.0427 +/- 0.1879 | 0.1629 +/- 0.0552 | 16.2787 +/- 12.5447 | 0.0633 |
| **Frequency-Based** | 0.0333 +/- 0.1826 | -0.1618 +/- 0.0449 | 16.5473 +/- 12.3412 | 0.0000 |
| **Random** | 0.0337 +/- 0.1825 | -0.0066 +/- 0.0570 | 16.3540 +/- 11.9608 | 0.0167 |

## Hypothesis Testing vs. Baselines (Wilcoxon + Holm-Bonferroni)

| Baseline Comparison | Metric | Data Trust Mean | Baseline Mean | p-value (raw) | Holm Significant (alpha=0.05) | Cliff's Delta |
|---|---|---|---|---|---|---|
| Impact-Aware vs Severity-Based | NDCG@10 | 0.0333 | 0.0427 | 3.1731e-01 | No | -0.0322 |
| Impact-Aware vs Severity-Based | Regret@10 | 16.5473 | 16.2787 | 3.1731e-01 | No | -0.0167 |
| Impact-Aware vs Frequency-Based | NDCG@10 | 0.0333 | 0.0333 | 1.0000e+00 | No | 0.0000 |
| Impact-Aware vs Frequency-Based | Regret@10 | 16.5473 | 16.5473 | 1.0000e+00 | No | 0.0000 |
| Impact-Aware vs Random | NDCG@10 | 0.0333 | 0.0337 | 1.0881e-01 | No | -0.0967 |
| Impact-Aware vs Random | Regret@10 | 16.5473 | 16.3540 | 1.0881e-01 | No | -0.0056 |

## Weight Sensitivity Ablation Study

| Configuration | NDCG@10 | Regret@10 | Spearman rho |
|---|---|---|---|
| Standard (0.50, 0.30, 0.20) | 0.0000 | 12.4000 | 0.0970 |
| Impact-Heavy (0.80, 0.10, 0.10) | 0.0000 | 12.4000 | 0.0988 |
| Severity-Heavy (0.20, 0.70, 0.10) | 0.0000 | 12.4000 | 0.0970 |
| Equal-Weights (0.33, 0.33, 0.33) | 0.0000 | 12.4000 | 0.0970 |

## Honest Findings (Scientific Rule 8)

- **Impact-Aware vs. Baselines (Computed Results)**: Across 10 seeds x 3 error rates on Synthetic Retail (`UnitPrice` sum), Impact-Aware achieved higher Spearman rank correlation (`0.1458`) than Frequency-Based (`-0.1618`) and Random (`-0.0066`), but did **not** beat Severity-Based (`0.1629` Spearman, `0.0427` NDCG@10 vs `0.0333`, `16.2787` Regret@10 vs `16.5473`) or Random on NDCG@10 (`0.0333` vs `0.0337`) and Regret@10 (`16.5473` vs `16.3540`). None of the Wilcoxon signed-rank differences were statistically significant after Holm-Bonferroni correction (all p > 0.05).
- **Weight Sensitivity**: Varying `(w_impact, w_severity, w_confidence)` yielded nearly identical NDCG@10 (`0.0000`) and Regret@10 (`12.4000`), with Impact-Heavy `(0.80, 0.10, 0.10)` slightly increasing Spearman rho (`0.0988` vs `0.0970`).