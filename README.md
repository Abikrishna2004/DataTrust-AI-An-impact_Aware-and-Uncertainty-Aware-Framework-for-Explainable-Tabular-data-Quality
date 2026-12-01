# Data Trust

[![CI](https://github.com/datatrust/data-trust/actions/workflows/ci.yml/badge.svg)](https://github.com/datatrust/data-trust/actions/workflows/ci.yml)

Data Trust is an enterprise-grade platform for context-sensitive data quality assessment, impact-aware issue prioritization, and uncertainty-calibrated safe data repair.

---

## Architecture Stack

- **Backend**: Python 3.11+, FastAPI, Pydantic v2 (`pydantic-settings`), SQLAlchemy 2, Alembic, PostgreSQL 16, Redis 7.
- **Data & Scientific Libraries**: Pandas, NumPy, SciPy, scikit-learn, RapidFuzz.
- **Frontend**: React 18, TypeScript (`strict`), Vite, Tailwind CSS, shadcn/ui, Recharts, TanStack Query, Axios.
- **Infrastructure**: Docker Compose, GitHub Actions CI, Pre-commit hooks (`ruff`, `mypy`, `eslint`, `prettier`, `detect-secrets`).

---

## Repository Structure

```
data-trust/
├── .agent/rules/datatrust.md       # Agent scientific & engineering rules
├── .github/workflows/ci.yml        # Continuous integration pipeline
├── .pre-commit-config.yaml         # Pre-commit hook definitions
├── docker-compose.yml              # Container orchestration (Postgres, Redis, Backend, Frontend)
├── Makefile                        # Common developer commands
├── README.md                       # Setup and operational instructions
├── CONTRIBUTING.md                 # Contribution guidelines
├── CITATION.cff                    # Citation metadata
├── LICENSE                         # Project license
├── docs/
│   ├── adr/                        # Architecture Decision Records
│   ├── EXPERIMENT_PROTOCOL.md      # Locked evaluation protocol (RQ1-RQ6)
│   └── related_work/               # Capability matrix, literature bib & research gap
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml              # Project metadata & tool configs
│   ├── requirements.txt            # Pinned dependencies
│   ├── app/
│   │   ├── main.py                 # FastAPI application factory
│   │   ├── core/                   # Config, JSON logging, request-ID middleware
│   │   ├── api/v1/endpoints/       # API routers (health, metrics, repairs)
│   │   └── schemas/                # Pydantic schemas
│   └── tests/                      # Pytest async test suite
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── tsconfig.json               # Strict TypeScript config
    ├── vite.config.ts
    ├── src/                        # React components, pages, hooks, api client
    └── tests/                      # Vitest test suite
```

---

## Getting Started

### Prerequisites

- **Python**: 3.11+
- **Node.js**: 20+ (with npm 10+)
- **Docker & Docker Compose**: (v2.20+) for containerized deployment

---

### Option 1: Quickstart with Docker Compose

1. Clone repository:
   ```bash
   git clone https://github.com/datatrust/data-trust.git
   cd data-trust
   ```

2. Start all services:
   ```bash
   docker compose up -d --build
   ```

3. Verify running containers:
   ```bash
   docker compose ps
   ```

4. Access services:
   - Frontend UI: [http://localhost:3000](http://localhost:3000)
   - Backend API Docs: [http://localhost:8000/api/v1/docs](http://localhost:8000/api/v1/docs)
   - Health Endpoint: [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)

5. Stop services:
   ```bash
   docker compose down
   ```

---

### Option 2: Local Development Setup

#### 1. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Run FastAPI development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### 2. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run Vite dev server
npm run dev
```

The frontend will be available at [http://localhost:3000](http://localhost:3000).

---

## Testing & Quality Gates

### Run All Tests

```bash
# Using Makefile
make test

# Or individually:
# Backend (Pytest with coverage >= 85% requirement):
cd backend && pytest --cov=app --cov-report=term-missing

# Frontend (Vitest):
cd frontend && npm run test:run
```

### Run Linters & Type Checking

```bash
# Using Makefile
make lint

# Or individually:
# Backend (Ruff & mypy strict):
cd backend && ruff check . && ruff format --check . && mypy --strict app

# Frontend (tsc strict & ESLint):
cd frontend && npx tsc --noEmit && npm run lint
```

### Auto-formatting

```bash
make format
```

---

## Scientific & Engineering Governance

All research and software contributions strictly follow the rules documented in `AGENTS.md`:
- **Scientific Rule 1**: Trust Score measures check compliance, never unverified real-world correctness.
- **Scientific Rule 2**: Outliers are unusual, not incorrect. Never auto-delete without human approval.
- **Scientific Rule 3**: LLMs explain and recommend only; only validated whitelisted Python functions execute approved repairs.
- **Scientific Rule 4**: Original data is immutable; every repair creates a new version with provenance and rollback capabilities.
- **Scientific Rule 5**: Zero hallucinated results. All numbers originate from logged runs.
- **Scientific Rule 6**: Algorithms are frozen to `IMPLEMENTATION_PLAN.md` Section C; modifications require an ADR in `docs/adr/`.
