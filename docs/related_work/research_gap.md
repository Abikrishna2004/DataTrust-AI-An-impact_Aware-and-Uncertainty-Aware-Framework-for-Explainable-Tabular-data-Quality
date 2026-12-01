# Research Gap and Contributions

Based on the verified capabilities of existing industrial tools and academic systems presented in `capability_matrix.md`, this document provides a precise, cautious statement of the research gap and delineates the three primary contributions of the Data Trust system.

---

## 1. Precise Statement of the Research Gap

Modern data management systems exist largely in two disconnected silos:

1. **Rule-Based Validation Engines (Industrial Tools)**: Systems like Great Expectations, Pandera, Soda, and Deequ offer powerful declarative languages to detect schema violations, missing values, and distributional anomalies. However:
   - They treat all check violations with uniform severity or rely on manually assigned static alert levels, completely unaware of whether a violation impacts downstream predictive models or business metrics.
   - They are strictly diagnostic: they neither compute repair suggestions nor quantify repair uncertainty, offering no automated repair or abstention mechanisms.
   - Their aggregate reporting is limited to heuristic pass-rate percentages (e.g., "94% of expectations passed") rather than principled, dimension-grounded quality scoring.

2. **Automated Cleaning Systems (Academic Research)**: Systems like HoloClean, Baran, and ActiveClean address specific aspects of automated repair:
   - **ActiveClean** pioneered downstream-aware cleaning, but its mathematical formulation is strictly restricted to convex statistical models (linear/logistic regression, SVM) trained via Stochastic Gradient Descent (SGD) and assumes a human oracle provides error-free repairs.
   - **CleanML** empirically demonstrated across 14 benchmarks that data cleaning does *not* consistently improve downstream machine learning performance (often degrading accuracy or having negligible effect), proving the necessity of impact-aware cleaning, but CleanML remains a post-hoc benchmarking study rather than an operational system.
   - **HoloClean** and **Baran** perform statistical repairs with confidence estimation and abstention, but their repairs are completely task-agnostic (maximizing intrinsic likelihood under integrity constraints or local context), they do not compute composite dataset quality scores, and they lack transactional immutability and provenance tracking.
   - **cleanlab** accurately quantifies label uncertainty and abstains on noisy examples via Confident Learning, but its scope is confined strictly to classification labels, leaving tabular feature errors, schema violations, and multi-dimensional quality unaddressed.

**The Gap**: No existing system provides an end-to-end framework that unifies:
1. Prioritizing data quality checks and anomalies by their downstream sensitivity/impact;
2. Formulating a context-sensitive, multi-dimensional Trust Score that measures compliance without making unverified factual claims; and
3. Executing uncertainty-calibrated, safe repairs that adhere to strict immutability, provenance, and human-in-the-loop oversight.

---

## 2. Core Contributions and Differentiation

### Contribution 1: Impact-Aware Prioritization
- **Definition**: Prioritizing detected data anomalies, rule violations, and outliers according to their estimated impact on downstream analytical tasks and predictive models, ensuring human and computational effort is directed where it matters most.
- **Closest Prior Work**:
  - *ActiveClean (Krishnan et al., PVLDB 2016)*: Uses gradient-based value of information ($\|\nabla \ell(w) + M_x \Delta_x\|$) to sample records for cleaning in convex loss models.
  - *CleanML (Li et al., ICDE 2021)*: Evaluates empirical differences in ML model performance before and after cleaning pipelines.
- **How Data Trust Differs**:
  - ActiveClean requires the downstream model to be an SGD-trained convex model and relies on an external human oracle to provide ground truth clean values during training.
  - CleanML evaluates pipeline accuracy empirically across static datasets but does not prioritize individual records or checks within an operational workflow.
  - Data Trust generalizes impact-aware prioritization to heterogeneous tabular quality checks (outliers, missingness, schema errors, fuzzy duplicates) using downstream sensitivity and feature attribution, operating across modern machine learning architectures and analytical pipelines without being restricted to convex SGD.

---

### Contribution 2: Context-Sensitive Trust Score
- **Definition**: A normalized, multi-dimensional score measuring dataset compliance across core quality dimensions (completeness, validity, consistency, uniqueness), weighted by contextual relevance and check criticalities.
- **Closest Prior Work**:
  - *Great Expectations Data Docs (2020)*: Summarizes validation results via raw pass/fail counts and percentage of passed expectations.
  - *Soda Cloud Health Trends (2023)*: Tracks incident counts and check execution outcomes over time.
  - *cleanlab / Confident Learning (Northcutt et al., JAIR 2021)*: Provides an overall dataset label health score representing average label quality.
- **How Data Trust Differs**:
  - Pass-rate percentages (Great Expectations, Soda) treat all assertions equally and conflate trivial format checks with fatal data corruptions.
  - cleanlab's health score is strictly an assessment of classification label correctness, providing no coverage of tabular feature distributions or schema integrity.
  - Data Trust provides a mathematically sound, multi-dimensional composite score reflecting explicit quality dimensions. Critically, in accordance with **Scientific Rule 1**, the Data Trust Score is defined strictly as a measurement of *compliance with selected quality checks*, explicitly rejecting any claims of factual truth or probability of real-world correctness.

---

### Contribution 3: Uncertainty-Aware Safe Repair
- **Definition**: An error repair architecture where candidate repairs are scored with calibrated confidence, low-confidence edits are abstained, and all repairs are executed safely with human oversight, immutable versioning, and complete reversibility.
- **Closest Prior Work**:
  - *HoloClean (Rekatsinas et al., PVLDB 2017)*: Computes marginal posterior probabilities via factor graphs and denial constraints; abstains when marginal probability is below threshold $\tau$.
  - *Baran (Mahdavi & Abedjan, PVLDB 2020)*: Predicts candidate repair validity using an ensemble classifier (value-based, context embeddings, association rules) and abstains when candidate confidence is insufficient.
- **How Data Trust Differs**:
  - HoloClean and Baran generate automated in-place dataset modifications without provenance guarantees, versioned rollbacks, or conversational explanation.
  - In Data Trust, LLMs are strictly bounded by **Scientific Rule 3**: the LLM *explains and recommends only*—it is strictly prohibited from mutating data or hallucinating values.
  - Actual repair execution is delegated exclusively to validated, whitelisted Python repair functions with calibrated confidence metrics.
  - In accordance with **Scientific Rule 4**, original data is immutable; every repair generates a new versioned dataset with complete lineage and one-click reversibility.
  - In accordance with **Scientific Rule 2**, outliers and fuzzy matches are treated as "unusual" rather than "incorrect," preventing automated deletion and enforcing evidence-backed human approval.
