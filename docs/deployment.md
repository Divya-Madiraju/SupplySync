# Deployment & CI/CD Guide

## Local Development with Docker Compose

1. Copy `.env.example` to `.env` and update secrets before production use:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Redis, and the FastAPI backend:
   ```bash
   docker compose up --build
   ```
3. Verify readiness:
   ```bash
   curl http://localhost:8000/api/v1/ready
   ```

## Continuous Integration (GitHub Actions)

Every pull request targeting `main` executes `.github/workflows/ci.yml`:
- Provisions PostgreSQL 16 and Redis 7 service containers.
- Executes Alembic migrations (`alembic upgrade head`) when migration scripts are present.
- Runs the backend `pytest` suite with coverage reporting.
- Runs the frontend TypeScript/Vite build and Vitest suite when `frontend/` is present.
- Runs `python scripts/count_loc.py` to track first-party code metrics.
