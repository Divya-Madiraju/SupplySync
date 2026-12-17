# SupplySync

**Enterprise Supply Chain Management, Logistics Intelligence & Intelligent Operations Platform**

SupplySync provides centralized, multi-tenant visibility and operational control across the end-to-end supply chain lifecycle — from supplier onboarding, procurement, and inventory control to warehouse operations, transportation, shipment tracking, delivery management, automation, and AI/ML decision intelligence.

## Architecture Overview

- **Backend**: Python, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, PostgreSQL (primary), Redis (caching & task queuing), structured JSON logging.
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Recharts / Chart.js, open-source map visualization.
- **AI / ML & Analytics**: NumPy, Pandas, Scikit-learn, SciPy, NetworkX (demand forecasting, delay prediction, supplier scoring, route optimization, anomaly detection).
- **Infrastructure & QA**: Docker Compose, GitHub Actions CI, Pytest, Vitest, Playwright.

## Quick Start (Local Development)

### Using Docker Compose (PostgreSQL + Redis + Backend + Frontend)
```bash
docker compose up --build
```

### Backend (Local)
```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend (Local)
```bash
cd frontend
npm install
npm run dev
```

### Running Tests
```bash
# Backend tests (uses SQLite in-memory/temp fallback if DATABASE_URL is unset, or PostgreSQL when configured)
cd backend
pytest -v

# Frontend tests
cd frontend
npm test
```

### Measuring First-Party Lines of Code
```bash
python scripts/count_loc.py
```

## Documentation

- [System Architecture](docs/architecture.md)
- [Database Schema](docs/database-schema.md)
- [API Reference](docs/api-reference.md)
