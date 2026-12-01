.PHONY: help setup up down test test-backend test-frontend lint lint-backend lint-frontend format clean

help:
	@echo "Data Trust Development Commands:"
	@echo "  make setup          - Install backend and frontend dependencies"
	@echo "  make up             - Start containers via docker compose"
	@echo "  make down           - Stop running docker compose containers"
	@echo "  make test           - Run all backend and frontend tests"
	@echo "  make test-backend   - Run backend tests with pytest"
	@echo "  make test-frontend  - Run frontend tests with vitest"
	@echo "  make lint           - Run linters (ruff, mypy, eslint)"
	@echo "  make format         - Auto-format code (ruff format, prettier)"
	@echo "  make clean          - Remove temporary and cached files"

setup:
	@echo "Setting up Python backend..."
	cd backend && python -m pip install --upgrade pip && pip install -r requirements.txt
	@echo "Setting up Frontend..."
	cd frontend && npm install

up:
	docker compose up -d

down:
	docker compose down

test: test-backend test-frontend

test-backend:
	cd backend && pytest --cov=app --cov-report=term-missing

test-frontend:
	cd frontend && npm run test:run

lint: lint-backend lint-frontend

lint-backend:
	cd backend && ruff check . && mypy --strict app

lint-frontend:
	cd frontend && npx tsc --noEmit && npm run lint

format:
	cd backend && ruff format . && ruff check --fix .
	cd frontend && npx prettier --write "src/**/*.{ts,tsx,css,json}"

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name ".ruff_cache" -exec rm -rf {} +
	rm -rf backend/.coverage frontend/coverage
