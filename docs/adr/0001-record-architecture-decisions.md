# ADR 0001: Record Architecture Decisions

## Status
Accepted

## Date
2026-11-21

## Context
We need a structured mechanism to record architectural and scientific decisions made throughout the lifecycle of the Data Trust project. In accordance with Scientific Rule 6 ("Frozen Algorithm Registry: Algorithms are limited to the frozen list in IMPLEMENTATION_PLAN.md section C. Adding one requires an ADR in docs/adr/ with justification") and Repository Guidelines, any changes to frozen protocols, algorithms, or infrastructure boundaries must be formally justified and preserved.

## Decision
We will use Architecture Decision Records (ADRs) as documented by Michael Nygard. Each ADR will be stored as a markdown file in `docs/adr/` with the naming convention `NNNN-descriptive-title.md`.

Each ADR must contain:
1. **Title**: Numbered sequentially.
2. **Status**: Proposed, Accepted, Rejected, Deprecated, or Superseded.
3. **Date**: YYYY-MM-DD.
4. **Context**: The problem or requirement prompting the decision.
5. **Decision**: The chosen technical or scientific approach.
6. **Consequences**: Positive and negative trade-offs of the decision.
7. **Scientific & Governance Compliance**: Alignment with AGENTS.md rules.

## Consequences
- Every significant design choice and algorithm addition is auditable.
- Architectural drift and unvetted algorithmic modifications are prevented.
- Onboarding researchers and engineers can understand the historical rationale behind foundational constraints.
