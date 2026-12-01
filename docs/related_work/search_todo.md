# Search TODO: Topics for Subsequent Literature Review

This document catalogues foundational research areas and specific questions that must be searched, verified, and cross-referenced before formal citations can be incorporated into the project documentation. 

In accordance with **Scientific Rule 5** ("NEVER fabricate results, metrics, citations, or example numbers"), no unverified citations are asserted here as established fact; rather, each section outlines search queries, candidate papers to inspect, and target verification goals.

---

## 1. Data Quality Dimensions Literature
*Objective: Establish the formal axiomatic foundation for the Data Trust Score across standard quality dimensions.*

- **Core Questions to Answer**:
  - What are the canonical definitions of data quality dimensions in information systems literature (e.g., completeness, validity, accuracy, consistency, uniqueness, timeliness)?
  - How do foundational frameworks categorize intrinsic vs. contextual vs. representational data quality?
  - What formal mathematical properties (e.g., monotonicity, normalization in $[0, 1]$, sub-additivity) must a composite data trust metric satisfy?
- **Candidate References & Search Terms**:
  - Richard Y. Wang and Diane M. Strong (1996), *"Beyond Accuracy: What Data Quality Means to Data Consumers"*, Journal of Management Information Systems.
  - Carlo Batini, Cinzia Cappiello, Chiara Francalanci, and Andrea Maurino (2009), *"Methodologies for data quality assessment and improvement"*, ACM Computing Surveys (CSUR).
  - ISO/IEC 25012:2008 (*Data Quality model*) and ISO 8000 series.
- **Verification Tasks**:
  - Verify exact definitions of each dimension.
  - Confirm whether existing multi-dimensional scoring methods support weighted aggregations with strict compliance semantics (Scientific Rule 1).

---

## 2. Data Valuation & Downstream Impact Literature
*Objective: Ground the impact-aware prioritization algorithm in established data valuation and feature attribution theory.*

- **Core Questions to Answer**:
  - How can we quantify the marginal contribution of an individual record, feature, or quality violation to downstream predictive model performance?
  - What are the computational trade-offs between exact game-theoretic data valuation (Shapley value) and gradient-based or influence-based approximations?
  - How can sensitivity analysis guide quality check prioritization when downstream models are non-convex or black-box?
- **Candidate References & Search Terms**:
  - Amirata Ghorbani and James Zou (ICML 2019), *"Data Shapley: Equitable Valuation of Data for Machine Learning"*.
  - Pang Wei Koh and Percy Liang (ICML 2017), *"Understanding Black-box Predictions via Influence Functions"*.
  - Ruoxi Jia et al. (AISTATS 2019 / VLDB 2019), Efficient data valuation approximations in machine learning pipelines.
  - Leave-one-out (LOO) error, infinitesimal jackknife, and permutation-based feature importance.
- **Verification Tasks**:
  - Verify feasibility and computational complexity of calculating data valuation on large tabular datasets.
  - Identify lightweight approximations suitable for interactive validation workflows.

---

## 3. Data Debugging and Model-Driven Diagnostics
*Objective: Explore how prior systems debug machine learning pipelines and identify problematic data slices.*

- **Core Questions to Answer**:
  - How do modern data debugging frameworks identify which subset or slice of input data causes model failures or performance degradation?
  - How do provenance-aware debugging tools trace dirty records through feature engineering transformations?
- **Candidate References & Search Terms**:
  - Yeounoh Chung et al. (SIGMOD 2019), *"Slice Finder: Automated Data Slicing for Model Validation"*.
  - Neoklis Polyzotis et al. (SIGMOD 2017 / KDD 2019), Google TFDV (*TensorFlow Data Validation*) and data management for ML.
  - Muhammad Bilal Zafar et al. / Cerebro / DataScope frameworks.
- **Verification Tasks**:
  - Verify how slice finding differs from individual cell/row quality checking.
  - Check whether any system links data slice discovery to automated whitelisted repair functions.

---

## 4. Record Linkage & Fuzzy Matching Calibration
*Objective: Define rigorous calibration and uncertainty bounds for duplicate detection and record linkage.*

- **Core Questions to Answer**:
  - How are similarity scores (e.g., Levenshtein, Jaro-Winkler, Monge-Elkan, embedding cosine similarity) calibrated into posterior match probabilities?
  - How can human-in-the-loop active learning minimize false-positive merges in fuzzy record matching?
  - What evidence criteria should be required before flagging records for human deduplication approval (Scientific Rule 2)?
- **Candidate References & Search Terms**:
  - Ivan P. Fellegi and Alan B. Sunter (1969), *"A Theory for Record Linkage"*, Journal of the American Statistical Association.
  - Peter Christen (2012), *"Data Matching: Concepts and Techniques for Record Linkage, Entity Resolution, and Duplicate Detection"*, Springer.
  - DeepMatcher (Mudgal et al., SIGMOD 2018) / Ditto (Li et al., PVLDB 2020) entity resolution benchmarks.
- **Verification Tasks**:
  - Retrieve exact probability calibration methods (Platt scaling, isotonic regression) for string similarity scores.
  - Confirm the protocol for presenting match evidence to human reviewers without auto-deleting records.

---

## 5. Error Detection & Data Cleaning Benchmarks
*Objective: Identify standardized benchmark datasets with known ground truth errors to evaluate Data Trust empirically.*

- **Core Questions to Answer**:
  - What are the standard benchmark datasets used in error detection and repair research (e.g., Hospital, Flights, Beers, Rayyan, Adult, Tax)?
  - How are synthetic error injection tools (e.g., BART) parameterized to simulate realistic typos, missing values, outliers, and domain rule violations?
  - What train/validation/test evaluation protocol ensures zero data leakage when evaluating repair models (Scientific Rule 7)?
- **Candidate References & Search Terms**:
  - Patricia C. Arocena et al. (SIGMOD 2015), *"Messing Up with BART: Error Generation for Evaluating Data-Cleaning Algorithms"*.
  - CleanML Benchmark Repository (Li et al., 2021) and accompanying dirty/clean dataset pairs.
  - Raha/Baran benchmark suite (available on GitHub: `qcri/raha`).
- **Verification Tasks**:
  - Download and inspect schemas and ground truth annotations for at least 3 standard datasets (e.g., Hospital, Adult, Flights).
  - Verify baseline precision, recall, and F1 metrics reported by prior tools on these datasets.

---

## 6. Conference Scope and Publication Venue Analysis
*Objective: Determine the target publication venues and align contribution framing with community expectations.*

- **Venues to Analyze**:
  - **ACM SIGMOD / PVLDB (Research Track)**: Focuses on scalability, database internals, query optimization, and formal data cleaning systems (e.g., Raha, HoloClean, ActiveClean).
  - **PVLDB / SIGMOD (Industrial & Applications Track)**: Focuses on production data quality platforms, enterprise architectures, and practical deployments (e.g., Deequ).
  - **IEEE ICDE**: Data engineering, cleaning benchmarks (e.g., CleanML), and automated data pipelines.
  - **NeurIPS (Datasets and Benchmarks Track)**: Focuses on data-centric AI, dataset quality, label error quantification, and benchmark rigor (e.g., cleanlab, benchmark evaluations).
  - **ACM KDD (Applied Data Science Track)**: Focuses on practical machine learning pipelines, data reliability, and downstream utility impact.
- **Verification Tasks**:
  - Check CFP deadlines, page limits, and submission tracks for the next cycle of PVLDB, SIGMOD, ICDE, and NeurIPS D&B.
  - Review recent accepted papers on data quality and cleaning to calibrate formatting, baseline expectations, and evaluation standards.
