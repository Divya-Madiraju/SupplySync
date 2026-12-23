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

# Frontend unit tests (Vitest)
cd frontend
npm test

# Frontend E2E tests (Playwright)
cd frontend
npm run build
npm run test:e2e
```

### Measuring First-Party Lines of Code
```bash
python scripts/count_loc.py
```

## Implemented Modules (Phases 1–4)

- **Phase 1 (Foundation)**: Multi-tenant Organizations, RBAC Permissions & Roles, JWT Refresh Rotation, Immutable Audit Logs, Docker Compose & CI/CD.
- **Phase 2 (Core Supply Chain)**: Product Catalog, Supplier Management, Procurement & PO Workflows, Warehouse Management (WMS), Inventory Control, Stock Transfers & Lot Tracking.
- **Phase 3 (Logistics & Transportation)**: Shipment Management, Simulated-GPS & Manual Shipment Tracking, Milestones & Exceptions, Transportation Providers & Contracts, Fleet Vehicles, RBAC-Protected Drivers, Offline Route Planning & 2-Opt Optimization, Delivery Management, Proof of Delivery (POD), Freight Tariffs, Variance Invoice Auditing, and Logistics Executive Dashboard.
- **Phase 4 (Enterprise Operations, Quality, Compliance & Finance)**:
  - Contract Lifecycle Management (`contracts`, versions, approvals, SLA monitoring, automated renewals)
  - Quality Control & CAPA (`quality_inspections`, defects, supplier quality scorecards, corrective actions)
  - Supply Chain Compliance (`compliance_rules`, profiles, certifications, expiry alerts, supplier audits & violations)
  - Reverse Logistics (`return_authorizations`, dock inspections with restocking, repair/refurbishment orders, disposal & cost analytics)
  - Import & Export Trade (`trade_shipments`, customs milestones, internal declarations, verifiable trade documents, compliance screening)
  - Supply Chain Finance (`vendor_payments`, payment schedules, invoice settlement, 3-way PO/GRN & freight reconciliation, budget utilization)
  - Product Traceability & Recalls (`batch_origin_records`, chain-of-custody events, recall batch quarantine & notifications)
  - Cold Chain Monitoring (`cold_chain_profiles`, temperature readings flagged `is_simulated`, excursion alerts)
  - Distribution Network Management (`distribution_zones`, DC hub capacity utilization, inter-DC transfer plans)

## Documentation

- [System Architecture](docs/architecture.md)
- [Database Schema](docs/database-schema.md)
- [API Reference](docs/api-reference.md)
- [Deployment Guide](docs/deployment.md)
