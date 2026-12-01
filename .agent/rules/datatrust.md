# AGENTS.md — Data Trust Project Rules & Guidelines

This document outlines the mandatory Scientific and Engineering Rules governing all development, research, and agent operations in the Data Trust repository.

---

## I. Scientific Rules

1. **Trust Score Semantics**: The Trust Score measures compliance with selected quality checks. It never claims factual accuracy or probability of correctness.
2. **Outlier and Fuzzy-Match Handling**: Never auto-delete outliers or fuzzy-matched records. Require evidence and human approval. Outliers are "unusual", not "incorrect".
3. **Role of LLM & Safe Repairs**: The LLM explains and recommends only. It never edits data or invents values. Only validated, whitelisted Python functions execute approved repairs.
4. **Data Immutability & Reversibility**: Original data is immutable. Every repair creates a new dataset version with provenance and is reversible.
5. **No Hallucinated Results / Metrics**: NEVER fabricate results, metrics, citations, or example numbers in code, docs, or reports. Every number must come from a logged experiment run. Unknown values are written as `TODO`.
6. **Frozen Algorithm Registry**: Algorithms are limited to the frozen list in `IMPLEMENTATION_PLAN.md` section C. Adding one requires an Architecture Decision Record (ADR) in `docs/adr/` with justification.
7. **Strict Evaluation Splits**: Never tune thresholds or weights on test data. Use train/validation/test splits.
8. **Honest Reporting**: Report negative results honestly without omission or obfuscation.

---

## II. Engineering Rules

9. **Technology Stack**:
   - **Frontend**: React + TypeScript (strict) + Vite + Tailwind CSS + shadcn/ui + Recharts + TanStack Query
   - **Backend**: Python 3.11 + FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic
   - **Database**: PostgreSQL
   - **Data & Scientific Libraries**: Pandas, NumPy, SciPy, scikit-learn, RapidFuzz
10. **Code Quality & Testing Gates**:
    - **Backend**: `ruff`, `mypy --strict`, `pytest` with >=85% test coverage on `services/`.
    - **Frontend**: `eslint`, `tsc` (strict mode), `vitest`.
11. **Type Safety, Documentation & Cleanliness**: Type hints and docstrings everywhere. No dead code, no `TODO` left silently.
12. **Reproducibility Standard**: Every experiment is reproducible: fixed random seeds, YAML config, config hash, git commit hash, and library versions saved with each result.
13. **Version Control & Branching Strategy**: Conventional commits. One feature branch per task.
14. **Task Completion Protocol**: Each task ends with:
    - Tests run and passing
    - Results summary
    - Known limitations documented

---

## III. Operational Boundaries

- **Application Code**: Write no application code until foundational specs, ADRs, and verification structures are established.
- **Specification Dependencies**: All algorithm selection, score formulas, and repair mechanisms must strictly trace back to `docs/PROJECT_SPEC.md` and `docs/IMPLEMENTATION_PLAN.md`.
