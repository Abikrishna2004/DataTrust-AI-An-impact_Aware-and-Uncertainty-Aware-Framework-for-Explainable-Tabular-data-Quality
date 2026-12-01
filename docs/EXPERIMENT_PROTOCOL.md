# EXPERIMENT_PROTOCOL.md — Data Trust Scientific Evaluation Protocol

> **STATUS: LOCKED**  
> *In accordance with Scientific Rule 6 and Repository Engineering Guidelines, this evaluation protocol is frozen prior to experiment execution. Any retrospective or prospective alteration to hypotheses, metrics, thresholds, splits, baselines, or datasets requires a formally approved Architecture Decision Record (ADR) in `docs/adr/`.*
>
> *Per Scientific Rule 5, this protocol contains NO fabricated or placeholder result metrics. All experiment results must originate from logged execution runs.*

---

## 1. Research Questions and Falsifiable Hypotheses

The experimental evaluation is structured around six core Research Questions (RQ1–RQ6) mapping directly to the capabilities of the Data Trust framework:

### RQ1: Error Detection Fidelity
*Can multi-detector ensemble verification identify heterogeneous data errors (structural, statistical, semantic, and relational) with higher balanced accuracy and lower false positive rates than standalone heuristic detectors?*
- **Hypothesis 1 (H1)**: Across benchmark datasets, the Data Trust ensemble error detector achieves a statistically significant improvement in $F_1$-score ($\Delta F_1 \ge 0.05$) with a False Positive Rate (FPR) $\le 0.05$ compared to standalone baseline detectors (Pandas schema rules, standalone Isolation Forest).

### RQ2: Impact-Aware Issue Prioritization
*Does ranking detected quality issues by their downstream task sensitivity yield higher alignment with true downstream metric degradation than frequency- or severity-based heuristics?*
- **Hypothesis 2 (H2)**: Impact-aware ranking achieves a statistically significant higher rank agreement (Kendall's $\tau$ and Spearman's $\rho$) and superior top-$k$ normalized discounted cumulative gain ($\text{NDCG}@k$) with ground-truth downstream impact compared to:
  1. Frequency-based ranking (ranking issues by occurrence count),
  2. Severity-based ranking (ranking issues by static rule violation weight), and
  3. Random ranking.

### RQ3: Uncertainty Calibration and Abstention in Repair
*Does estimating repair confidence and abstaining on high-uncertainty candidate corrections improve overall repair precision and prevent catastrophic false modifications?*
- **Hypothesis 3 (H3)**: Enabling uncertainty-calibrated abstention reduces the False-Modification Rate (FMR) by at least 40% relative to forced non-abstaining repair models (Baran-style forced repair or deterministic mode/median imputation) while maintaining an Expected Calibration Error ($\text{ECE}$) $\le 0.08$.

### RQ4: Context-Sensitive Trust Score Validity
*Does the multi-dimensional Data Trust Score exhibit monotonic sensitivity to objective dataset corruption levels without violating its non-factual compliance semantics?*
- **Hypothesis 4 (H4)**: The composite Trust Score decreases monotonically as synthetic error injection rates increase from 0% to 20% (Spearman rank correlation with corruption rate $\rho \le -0.90$, $p < 0.001$), while maintaining identical compliance scores for identical check profiles across disparate data scales.

### RQ5: Computational Efficiency and Scaling
*Can the detection, scoring, and impact-prioritization pipeline scale to multi-million row datasets within interactive latency thresholds?*
- **Hypothesis 5 (H5)**: The end-to-end execution latency of detection and scoring exhibits sub-quadratic computational complexity ($O(N \log N)$ or better with respect to tuple count $N$), with memory footprint scaling linearly ($O(N \cdot D)$ for $D$ features), remaining within 60 seconds for $N = 100,000$ rows on standard commodity hardware.

### RQ6: Human-in-the-Loop Triage Utility
*Does presenting downstream-impact explanations alongside prioritized recommendations reduce human decision time and improve triage accuracy compared to unranked tabular error lists?*
- **Hypothesis 6 (H6)**: Human practitioners reviewing data errors with Data Trust impact explanations achieve a statistically significant reduction in mean time-to-triage ($\ge 30\%$ speedup) and an increased System Usability Scale (SUS) score ($\text{SUS} \ge 75$) compared to an unranked, explanation-free baseline interface.

---

## 2. Benchmark Datasets and Partitioning Protocol

### 2.1 Benchmark Suite Overview

The evaluation suite comprises four real-world benchmarks (including domains with known, human-annotated ground truth), one industrial retail dataset, and a synthetic injection corpus.

| Dataset | Domain | Tuples ($N$) | Attributes ($D$) | Error Types Present | Primary Source / Download Repository | License |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Hospital** (HDC) | Healthcare Quality | 1,000 | 17 | Real & injected typos, rule violations, missing values, conditional functional dependency (CFD) violations | [QCRI Raha Benchmark Repository](https://github.com/qcri/raha) / US Dept of Health & Human Services | Public Domain / CC0 |
| **Flights** | Transportation | 2,711 | 6 | Real web-scraping discrepancies, conflicting airline codes, delayed times | [CleanML Repository](https://github.com/WWords/CleanML) / [Raha Suite](https://github.com/qcri/raha) | CC-BY 4.0 |
| **Beers** | Consumer Goods | 2,410 | 11 | Inconsistent units (ounces/ABV), missing values, non-standard naming, fuzzy duplicates | [Craft Cans / Kaggle](https://www.kaggle.com/datasets/nickhould/craft-cans) / [Raha Suite](https://github.com/qcri/raha) | Open Data Commons (ODC-By) |
| **Online Retail** | E-Commerce Transactions | 541,909 | 8 | Negative quantities, anomalous unit prices, missing customer IDs, cancelled invoice codes | [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/352/online+retail) | Creative Commons Attribution 4.0 (CC-BY 4.0) |
| **Synthetic Corpus** | Configurable Tabular | $10^4$ to $10^6$ | 10 to 50 | Injected: missingness, Gaussian/Laplace outliers, domain violations, CFD corruptions, fuzzy typographical noise | Generated via standardized reproducible injection script (`scripts/inject_errors.py`) | MIT (Project Internal) |

### 2.2 Synthetic Error Injection Protocol

To evaluate sensitivity across controlled degradation levels (RQ4), clean partitions of the benchmark datasets and synthetically generated tables are corrupted at four discrete error rates:
- $\eta \in \{0.05, 0.10, 0.15, 0.20\}$ (i.e., 5%, 10%, 15%, 20% of cells corrupted).

Error injection types are uniformly distributed across:
1. **Missing Values**: MCAR (Missing Completely At Random) and MAR (Missing At Random) nullifications.
2. **Numeric Outliers**: Values perturbed to $x' = \mu \pm k \cdot \sigma$ ($k \in [3, 8]$) or swapped across extremes.
3. **Categorical / Typographical Noise**: Levenshtein edit noise (insertions, deletions, transpositions) with edit distance $d \in \{1, 2, 3\}$.
4. **Integrity Rule Violations**: Targeted corruption of dependent attributes violating defined Denial Constraints (e.g., swapping `State` while holding `ZipCode` constant).
5. **Fuzzy Entity Duplicates**: Cloning tuples with perturbation on high-entropy identifier fields.

### 2.3 Train / Validation / Test Splitting Policy

To enforce **Scientific Rule 7** (*"Never tune thresholds or weights on test data"*):
- Every dataset is split into three strictly disjoint partitions at the **tuple level**:
  - **Train Split (60%)**: Used for training error detectors, repair candidate generators, and fitting downstream surrogate models.
  - **Validation Split (20%)**: Used for tuning hyper-parameters, selecting detector ensemble thresholds, and optimizing calibration bins (isotonic/Platt scaling).
  - **Test Split (20%)**: Held-out completely until final evaluation. Under no circumstances are repair rules, priority weights, or thresholds tuned on the test split.
- For entity resolution / deduplication tasks, clustering and block splits are stratified to prevent records belonging to the same ground-truth entity cluster from leaking across the train/validation and test partitions.
- All random splits are governed by fixed seeds ($\text{seed} \in \{42, 43, \dots, 51\}$).

---

## 3. Formal Definitions, Issue Units, and Impact Measurement

### 3.1 Issue Units

Quality issues are categorized into two fundamental units:
1. **Cell-Level Issue Unit ($u_{\text{cell}}$)**:  
   Defined as a tuple coordinate $(i, j)$ where $i \in \{1, \dots, N\}$ indexes the row (record) and $j \in \{1, \dots, D\}$ indexes the attribute (column). Detection, outlier identification, imputation, and pattern validation operate over $u_{\text{cell}}$.
2. **Cluster/Pair-Level Issue Unit ($u_{\text{pair}}$ / $u_{\text{cluster}}$)**:  
   Defined as an unordered pair of record indices $(i_1, i_2)$ with $i_1 \ne i_2$ (or an equivalence class cluster $\mathcal{C} = \{i_1, i_2, \dots, i_m\}$) suspected of representing duplicate manifestations of the same underlying real-world entity. Duplicate detection and fuzzy record linkage operate over $u_{\text{pair}}$.

### 3.2 Ground-Truth Impact of an Issue

Let:
- $\mathcal{D}_{\text{dirty}}$ be the observed dataset containing errors.
- $\mathcal{D}_{\text{clean}}$ be the ground-truth clean dataset (or clean baseline from the injection log).
- $\mathcal{M}$ be a downstream model or analytical query evaluated via performance metric $\Phi(\mathcal{M}, \mathcal{D}_{\text{test}})$, such as Classification Accuracy, $F_1$, Mean Absolute Error (MAE), or an analytical aggregate (e.g., Revenue sum).

The **Ground-Truth Impact** $\mathcal{I}^*(u)$ of an issue $u$ is defined as the marginal metric change observed when **only** the true clean value(s) of issue unit $u$ are restored into the dirty dataset, leaving all other records uncleaned:

$$\mathcal{I}^*(u) = \left| \Phi\left(\mathcal{M}(\mathcal{D}_{\text{dirty}}^{(u \to \text{clean})}), \mathcal{D}_{\text{eval}}\right) - \Phi\left(\mathcal{M}(\mathcal{D}_{\text{dirty}}), \mathcal{D}_{\text{eval}}\right) \right|$$

where $\mathcal{D}_{\text{dirty}}^{(u \to \text{clean})}$ denotes the dataset wherein the cell(s) or record pair associated with $u$ are replaced with their true clean counterpart from $\mathcal{D}_{\text{clean}}$.

### 3.3 Predicted Impact and Circularity Risk Mitigation

The **Predicted Impact** $\widehat{\mathcal{I}}(u)$ is the system's estimated downstream metric change when applying the candidate repair $\hat{v}(u)$:

$$\widehat{\mathcal{I}}(u) = \Psi\left(u, \hat{v}(u), \mathcal{M}, \nabla \mathcal{L}, \mathcal{S}_j\right)$$

where $\Psi$ is the impact scoring function, $\nabla \mathcal{L}$ represents downstream loss gradients or feature attributions, and $\mathcal{S}_j$ represents column-level downstream task sensitivity.

#### Circularity Risk
*The Circularity Risk*: If the predicted impact $\widehat{\mathcal{I}}(u)$ depends on the proposed repair $\hat{v}(u)$ being correct, an inaccurate or hallucinated repair might predict a deceptively high impact. Furthermore, if downstream model feedback is used to evaluate repairs while simultaneously retraining or tuning on those same repairs, the evaluation creates a closed-loop confirmation bias.

#### Design Mitigations
To eliminate circularity and guarantee scientific validity:
1. **Separation of Priority Scoring from Repair Execution**: Impact-aware prioritization relies on **attribute-level sensitivity** (feature attribution, gradient bounds, and downstream model variance) and **anomaly magnitude**, rather than assuming the candidate repair value is ground truth.
2. **Strict Use of Out-of-Sample Surrogate Models**: Model sensitivities and loss gradients are calculated on the training/validation split; test-split impact is never fed back into repair selection.
3. **Bounded Sensitivity Bounds**: If candidate repair values are utilized to estimate directionality, the system reports an upper and lower bound on impact $[\widehat{\mathcal{I}}_{\min}(u), \widehat{\mathcal{I}}_{\max}(u)]$ derived from the extreme valid boundaries of the attribute domain, preventing erroneous repairs from generating inflated priority scores.
4. **Scientific Rule 3 Enforcement**: The LLM suggests and explains; it never generates numeric values for impact scoring or executes data mutations. Whitelisted Python routines compute mathematical sensitivities deterministically.

---

## 4. Evaluation Metrics

### 4.1 Error Detection Metrics
Evaluated cell-by-cell against the ground-truth error matrix $\mathbf{E}^* \in \{0, 1\}^{N \times D}$:
- **Precision ($P_{\text{det}}$)**: $\frac{TP}{TP + FP}$
- **Recall ($R_{\text{det}}$)**: $\frac{TP}{TP + FN}$
- **$F_1$-Score ($F_{1, \text{det}}$)**: $2 \cdot \frac{P_{\text{det}} \cdot R_{\text{det}}}{P_{\text{det}} + R_{\text{det}}}$
- **False Positive Rate ($\text{FPR}$)**: $\frac{FP}{FP + TN}$

### 4.2 Error Repair Metrics
Evaluated over all cells flagged as erroneous:
- **Repair Precision ($P_{\text{rep}}$)**: Proportion of applied repairs that exactly match the ground-truth clean value:
  $$P_{\text{rep}} = \frac{|\{u \in \mathcal{U}_{\text{repaired}} : \hat{v}(u) = v^*(u)\}|}{|\mathcal{U}_{\text{repaired}}|}$$
- **Repair Recall ($R_{\text{rep}}$)**: Proportion of all true errors in the dataset that were successfully repaired to their clean value:
  $$R_{\text{rep}} = \frac{|\{u \in \mathcal{U}_{\text{errors}} : \hat{v}(u) = v^*(u)\}|}{|\mathcal{U}_{\text{errors}}|}$$
- **False-Modification Rate ($\text{FMR}$)**: Proportion of clean cells erroneously modified, or corrupted cells repaired to an incorrect value:
  $$\text{FMR} = \frac{|\{u \in \mathcal{U}_{\text{repaired}} : \hat{v}(u) \ne v^*(u)\}|}{|\mathcal{U}_{\text{repaired}}|}$$

### 4.3 Issue Prioritization and Ranking Metrics
Evaluated by comparing the predicted priority ordering $\pi_{\text{pred}}$ against the ground-truth impact ordering $\pi^*$ for the top-$k$ issues ($k \in \{10, 25, 50, 100\}$):
- **Kendall's Rank Correlation ($\tau$)**: Measures pairwise order concordance:
  $$\tau = \frac{C - D}{\frac{1}{2} n (n - 1)}$$
  where $C$ is concordant pairs and $D$ is discordant pairs.
- **Spearman's Rank Correlation ($\rho$)**: Pearson correlation between the ranked variables.
- **Normalized Discounted Cumulative Gain at $k$ ($\text{NDCG}@k$)**:
  $$\text{DCG}@k = \sum_{r=1}^k \frac{2^{\mathcal{I}^*(\pi_{\text{pred}}[r])} - 1}{\log_2(r + 1)}, \quad \text{NDCG}@k = \frac{\text{DCG}@k}{\text{IDCG}@k}$$
  where $\text{IDCG}@k$ is the ideal DCG under perfect ground-truth ordering $\pi^*$.
- **Top-$k$ Precision ($P@k$)**: Fraction of the top-$k$ prioritized issues that belong to the true top-$k$ highest-impact issues.
- **Regret at $k$ ($\text{Regret}@k$)**: The lost impact potential resulting from prioritizing the predicted top-$k$ instead of the optimal top-$k$:
  $$\text{Regret}@k = \sum_{r=1}^k \mathcal{I}^*(\pi^*[r]) - \sum_{r=1}^k \mathcal{I}^*(\pi_{\text{pred}}[r])$$

### 4.4 Uncertainty Calibration and Abstention Metrics
- **Brier Score ($\text{BS}$)**: Mean squared error between predicted repair confidence $p_i \in [0, 1]$ and binary repair correctness $y_i \in \{0, 1\}$:
  $$\text{BS} = \frac{1}{|\mathcal{U}|} \sum_{i=1}^{|\mathcal{U}|} (p_i - y_i)^2$$
- **Expected Calibration Error ($\text{ECE}$)**: Partitioning confidence predictions into $M = 10$ equally spaced bins $B_m \subset (0, 1]$:
  $$\text{ECE} = \sum_{m=1}^M \frac{|B_m|}{|\mathcal{U}|} \left| \text{acc}(B_m) - \text{conf}(B_m) \right|$$
- **Reliability Diagrams**: Visual plotting of empirical bin accuracy $\text{acc}(B_m)$ against average bin confidence $\text{conf}(B_m)$ with diagonal reference ($y = x$).
- **Risk-Coverage Curve (Coverage vs. Accuracy)**: Plotting repair accuracy as a function of dataset coverage as the abstention confidence threshold $\tau_{\text{abstain}}$ sweeps from $0.0$ to $1.0$.

### 4.5 Efficiency and Scalability Metrics
- **Wall-Clock Latency ($T_{\text{wall}}$)**: Execution time in seconds, separated into:
  1. Detection time ($T_{\text{det}}$),
  2. Scoring and ranking time ($T_{\text{rank}}$),
  3. Repair generation and validation time ($T_{\text{rep}}$).
- **Peak Memory Usage ($M_{\text{peak}}$)**: Maximum resident set size (RSS) recorded in megabytes (MB) via `tracemalloc` / `psutil`.
- **Scaling Exponent ($\alpha$)**: Empirical fitting of $T_{\text{wall}} \approx \beta \cdot N^\alpha$ across sample sizes $N \in \{10^3, 10^4, 10^5, 10^6\}$.

### 4.6 Usability Metrics (Human Evaluation)
- **System Usability Scale ($\text{SUS}$)**: Standard 10-item Likert questionnaire yielding a composite score $\in [0, 100]$.
- **Time to Triage Decision ($T_{\text{decision}}$)**: Seconds elapsed between presenting an issue and the human reviewer executing an action (Approve Repair, Reject, Defer).
- **Reviewer Triage Accuracy ($A_{\text{triage}}$)**: Proportion of human triage decisions that align with ground truth.

---

## 5. Baselines and Comparison Scope

To ensure fair and rigorous comparison, external tools are evaluated **only on the functions they natively provide**, preventing strawman comparisons.

### 5.1 Prioritization and Ranking Baselines
1. **Random Ranking**: Issues are ordered uniformly at random ($\pi_{\text{rand}} \sim \text{Uniform}(\mathcal{S}_n)$). Provides the empirical lower bound.
2. **Frequency-Based Ranking**: Issues are ordered by the frequency of occurrence of the rule violation or categorical value in the dataset.
3. **Severity-Based Ranking**: Issues are ordered by static rule criticalities (e.g., Schema Violation = 1.0, Null = 0.7, Outlier = 0.4), ignoring downstream task sensitivity.
4. **Oracle Ranking ($\pi^*$)**: Issues are ordered by exact ground-truth downstream impact $\mathcal{I}^*(u)$. Represents the theoretical upper bound.

### 5.2 Error Detection and Repair Baselines
1. **Pandas Schema Rules Alone**: Deterministic type checks, regex matching, and null checks using standard Pandas assertions.
2. **Isolation Forest Alone**: Unsupervised isolation forest run over continuous numerical columns (default contamination parameter = 0.05).
3. **Median / Mode Imputation**: Replacing detected numerical errors with column median and categorical errors with column mode.
4. **Always-Merge Duplicates**: Naive entity resolution baseline merging any record pair with string similarity above a default threshold (0.80), without abstention or human confirmation.
5. **OpenRefine (v0.3.7+)**: Evaluated on its native clustering algorithms (Key Collision, Levenshtein, PPM) for string and entity deduplication.
6. **Great Expectations (v0.18+)**: Evaluated on its declarative Expectation Suites for validation pass/fail detection.
7. **ydata-profiling (v4.6+)**: Evaluated on its rule-based alert generation (outliers, missingness, correlation alerts).

---

## 6. Statistical Rigor and Significance Testing Protocol

To satisfy **Scientific Rule 12** (*Reproducibility Standard*) and **Scientific Rule 8** (*Honest Reporting*):

### 6.1 Repetitions and Seed Management
- Every experimental configuration is executed across **at least 10 independent runs** utilizing fixed, documented pseudo-random seeds:
  $$\text{Seeds} = [42, 43, 44, 45, 46, 47, 48, 49, 50, 51]$$
- All stochastic elements (data splits, synthetic injection permutations, model initializations, bootstrapping) must be bound to these explicit seeds.

### 6.2 Point Estimates and Confidence Intervals
- For all scalar metrics, report the sample Mean and Sample Standard Deviation:
  $$\bar{X} \pm s$$
- Compute **95% Bootstrap Confidence Intervals (CI)** using the percentile bootstrap method with $B = 10,000$ resamples:
  $$\text{CI}_{95\%} = \left[ q_{0.025}^*, q_{0.975}^* \right]$$

### 6.3 Hypothesis Testing and Multiple Comparisons
- **Paired Comparisons**: When comparing Data Trust against a baseline across common benchmark datasets and splits, use the non-parametric **Wilcoxon signed-rank test** (two-tailed). Parametric Student's t-tests are prohibited due to non-normality of rank and error metrics.
- **Multiple Testing Correction**: When conducting multiple pairwise comparisons across algorithms or datasets, family-wise error rates are controlled using the **Holm-Bonferroni step-down procedure** at overall significance level $\alpha = 0.05$.
- **Effect Sizes**:
  - For non-parametric comparisons, compute **Cliff's delta ($d_{\text{Cliff}}$)**:
    $$d_{\text{Cliff}} = \frac{\#(\text{DataTrust} > \text{Baseline}) - \#(\text{DataTrust} < \text{Baseline})}{N_1 \cdot N_2}$$
    Interpreted as: $|d| < 0.147$ (negligible), $< 0.33$ (small), $< 0.474$ (medium), $\ge 0.474$ (large).
  - For continuous Gaussian metrics, compute **Cohen's $d$**.

---

## 7. Systematic Ablation Studies

To isolate the specific architectural mechanisms responsible for performance gains, five controlled ablation variants are evaluated under identical data partitions:

1. **Ablation 1: Leave-One-Detector-Out (LODO)**
   - Systematically remove one detector module from the ensemble:
     - Remove Schema/Pattern Validator,
     - Remove Outlier Detector (Isolation Forest / Robust Z-score),
     - Remove Fuzzy Duplicate Linker (RapidFuzz),
     - Remove Relational / Functional Dependency Checker.
   - *Goal*: Measure marginal contribution of each detector to overall $F_1$ and FPR (RQ1).

2. **Ablation 2: Priority Weight Sensitivity Sweep**
   - Systematically vary the weighting hyperparameters $\mathbf{w} = (w_{\text{impact}}, w_{\text{severity}}, w_{\text{frequency}})$ on a simplex grid ($\sum w_i = 1$, step size 0.1).
   - *Goal*: Verify whether impact-aware weighting dominates frequency and severity components across varying downstream tasks (RQ2).

3. **Ablation 3: Removal of Uncertainty Calibration**
   - Disable Platt scaling and temperature scaling on repair confidence scores; use raw heuristic model outputs directly as confidence.
   - *Goal*: Measure the degradation in Brier score and ECE (RQ3).

4. **Ablation 4: Forced Repair vs. Abstention (No Abstention)**
   - Set abstention threshold $\tau_{\text{abstain}} = 0.0$, forcing the system to execute the top-1 repair candidate for every flagged issue regardless of confidence.
   - *Goal*: Measure the resulting surge in False-Modification Rate (FMR) to validate the necessity of abstention (RQ3).

5. **Ablation 5: Impact vs. Frequency Decomposition**
   - Compare pure impact ranking ($w_{\text{impact}} = 1.0$) against pure frequency ranking ($w_{\text{freq}} = 1.0$) and pure severity ranking ($w_{\text{sev}} = 1.0$) across varying downstream predictive models (Random Forest, Gradient Boosting, Logistic Regression).
   - *Goal*: Validate that downstream impact alignment does not collapse to simple frequency heuristics.

---

## 8. Threats to Validity and Documented Limitations

### 8.1 Internal Validity
- **Data Leakage Risk**: Leakage of test split distributions into repair candidate generators or detector rules.  
  *Mitigation*: Automated split validation assertions in test harnesses; strict physical isolation of test sets.
- **Implementation Bugs in Baselines**: Flawed baseline implementations leading to artificially depressed baseline scores.  
  *Mitigation*: Baselines rely exclusively on official upstream libraries (e.g., `scikit-learn`, `great_expectations`, `ydata-profiling`) using documented standard configurations.

### 8.2 External Validity
- **Generalizability Beyond Benchmarks**: Cleaned benchmarks (Hospital, Flights, Beers) may reflect specific data entry artifacts not present in streaming or high-dimensional sensor data.  
  *Mitigation*: Inclusion of the large-scale Online Retail transactional corpus and synthetic generators spanning diverse dimensions and distributions.
- **Downstream Model Dependency**: Sensitivity scores may vary depending on the chosen downstream model architecture.  
  *Mitigation*: Downstream evaluations are cross-validated across multiple distinct model families (linear models, tree ensembles, neural baselines).

### 8.3 Construct Validity
- **Trust Score Compliance vs. Accuracy**: Risk of users interpreting a high Trust Score as a guarantee of factual real-world truth.  
  *Mitigation*: Explicit architectural enforcement of **Scientific Rule 1**; Trust Score UI and documentation explicitly label scores as *Check Compliance* indices only.
- **NDCG and Metric Change Approximations**: First-order sensitivity approximations may diverge from combinatorial multi-error interactions.  
  *Mitigation*: Formal reporting of rank regret ($\text{Regret}@k$) alongside NDCG to capture real metric loss.

### 8.4 Known Limitations List
1. **High-Cardinality Entity Resolution**: Pairwise string comparisons without indexing blocks exhibit $O(N^2)$ worst-case scaling; block pruning heuristics are required on tables exceeding $10^5$ rows.
2. **Black-Box Downstream Pipelines**: If the downstream application is an uninspectable external API, gradient-based sensitivity cannot be computed directly and must fallback to permutation-based or variance-based feature sensitivity.
3. **No Automated Repair for Unstructured Text**: Repairs are restricted to tabular scalar values, categorical enums, and numerical bounds; unstructured free-text repair is out of scope.

---

## 9. Human-in-the-Loop User Study Protocol

> **ETHICS AND INSTITUTIONAL APPROVAL NOTICE**:  
> In compliance with academic and professional research ethics standards, this human evaluation protocol requires prior institutional ethics review (Institutional Review Board / Ethics Committee approval) or formalized participant written informed consent before active execution. No user study data may be collected without signed participant consent.

### 9.1 Participant Cohort Selection
- **Target Sample Size**: $N_{\text{participants}} = 24$ data practitioners (data engineers, data scientists, and quantitative analysts).
- **Eligibility Criteria**: At least 1 year of professional or academic experience working with tabular data and Python/SQL data cleaning tools.
- **Compensation**: Standard fair compensation according to institutional research guidelines ($25–$35/hour or local equivalent).

### 9.2 Study Design: Within-Subject Balanced Latin Square
- To control for individual subject skill variation, a **within-subject design** is employed.
- Each participant completes data quality triage on two comparable real-world dataset scenarios:
  - **Condition A (Control Interface)**: Standard unranked error list sorted by row index or arrival order, displaying raw detected violations without downstream impact scoring or LLM explanations.
  - **Condition B (Data Trust Interface)**: Impact-aware prioritized issue queue with downstream impact scores, calibrated confidence meters, and whitelisted repair suggestions explained by the LLM assistant.
- **Counterbalancing**: To eliminate order effects, participants are randomly assigned to balanced order groups using a $2 \times 2$ Latin Square:
  - Group 1: Condition A (Dataset 1) $\to$ Condition B (Dataset 2)
  - Group 2: Condition B (Dataset 1) $\to$ Condition A (Dataset 2)

### 9.3 Standardized Experimental Tasks
Participants are given a fixed 30-minute budget per condition to triage a table containing 50 detected quality issues (outliers, typos, missing values, duplicates):
1. **Task 1 (Inspection & Prioritization)**: Identify and select the top 10 most critical issues to address within a restricted cleaning time budget.
2. **Task 2 (Repair Decision)**: For each selected issue, review candidate fixes and select: `[Approve Whitelisted Repair]`, `[Reject / Keep Original]`, or `[Manual Edit]`.
3. **Task 3 (Outlier / Duplicate Review)**: Review flagged outliers and candidate duplicates; participants are instructed that outliers are "unusual, not necessarily incorrect" (Scientific Rule 2).

### 9.4 Measured Variables and Instruments
1. **Time to Complete Triage ($T_{\text{triage}}$)**: Total active seconds spent reviewing and resolving issues.
2. **Triage Decision Accuracy**: Precision of human approvals against ground-truth clean values.
3. **Avoidance of False Deletions**: Rate at which valid outlier records are correctly preserved rather than mistakenly deleted.
4. **System Usability Scale (SUS)**: Standardized 10-question instrument administered immediately following each condition.
5. **NASA-TLX Mental Workload**: Multi-dimensional subjective workload index (Mental Demand, Temporal Demand, Effort, Frustration).

### 9.5 Participant Informed Consent and Data Handling
- Participants receive a Participant Information Sheet detailing the study objectives, risks, and voluntary right to withdraw at any time without penalty.
- All collected interaction logs, decision timestamps, and questionnaire responses are anonymized with unique subject IDs (`SUBJ-01` to `SUBJ-24`).
- No personally identifiable information (PII) is stored in experiment repositories.

---

## 10. Protocol Locking and Change Governance

1. **Protocol Immutability**: The hypotheses, metrics, formulas, dataset splits, baseline scopes, and statistical thresholds defined in this document represent the locked scientific contract for the Data Trust project.
2. **Change Governance (ADR Required)**: Any post-hoc modification—such as adding a dataset, redefining a metric, altering significance thresholds, or introducing a baseline—must be formally documented in an Architecture Decision Record in `docs/adr/` citing:
   - Specific limitation or flaw discovered in the original protocol,
   - Precise mathematical formulation of the change,
   - Justification ensuring the change was not motivated by optimizing result outcomes (avoiding p-hacking / HARKing).
3. **Execution Traceability**: In accordance with Scientific Rule 12, all executed experiment runs must log the git commit hash of this protocol alongside random seeds, environment YAML, and library version lockfiles.
