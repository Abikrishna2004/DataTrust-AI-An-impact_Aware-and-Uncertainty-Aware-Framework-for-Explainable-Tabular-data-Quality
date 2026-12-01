# Contributing to Data Trust

Thank you for your interest in contributing to Data Trust!

## Scientific and Engineering Rules

All contributors must strictly adhere to the mandatory project rules outlined in `AGENTS.md`. Key principles include:

1. **Scientific Integrity**:
   - The Trust Score measures compliance with quality checks; it never claims factual accuracy (Scientific Rule 1).
   - Never auto-delete outliers or fuzzy-matched records. Outliers are "unusual", not "incorrect" (Scientific Rule 2).
   - LLMs explain and recommend only. Only validated, whitelisted Python functions execute approved repairs (Scientific Rule 3).
   - Original data is immutable; repairs create new versions with provenance and rollback capabilities (Scientific Rule 4).
   - NEVER fabricate results, metrics, or citations. Unknown values are written as `TODO` (Scientific Rule 5).
   - Algorithms must be approved in `docs/adr/` prior to inclusion (Scientific Rule 6).
   - Strict train/validation/test splits with zero leakage (Scientific Rule 7).

2. **Engineering Standards**:
   - Backend: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2. Linters: `ruff`, `mypy --strict`, `pytest` with $\ge 85\%$ coverage on services.
   - Frontend: React, TypeScript (`strict`), Vite, Tailwind CSS, shadcn/ui. Linters: `eslint`, `tsc` (strict), `vitest`.
   - Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).
   - One feature branch per task.

## Development Workflow

1. Fork the repository and create a feature branch (`git checkout -b feat/your-feature-name`).
2. Set up pre-commit hooks (`pre-commit install`).
3. Make changes following type safety and docstring conventions.
4. Run tests and linters:
   ```bash
   make lint
   make test
   ```
5. Submit a pull request with an explanation of changes, passing tests, and noted limitations.
