# SupplySync System Architecture

## 1. Architectural Principles

1. **Multi-Tenant Isolation**: Every operational entity belongs to an `organization_id` tenant boundary enforced at the service and API dependency layers.
2. **Modular Service Layer**: FastAPI routers stay thin (HTTP validation, dependency injection, response serialization), delegating business rules, transactions, and audit logging to dedicated service classes.
3. **Database Integrity**: Normalized PostgreSQL schema managed via SQLAlchemy 2.0 ORM and Alembic migrations, with explicit foreign keys, constraints, and composite indexes. A SQLite fallback engine is supported exclusively for fast local unit/integration testing when a live PostgreSQL instance is not attached.
4. **Honest Telemetry & AI**: Simulated shipment GPS events and ML predictions are explicitly tagged (`is_simulated`, `confidence_score`, `feature_contributions`) and never misrepresented as live hardware telemetry.
5. **Enterprise Security**: Argon2/PBKDF2/bcrypt password hashing, short-lived JWT access tokens + refresh tokens, role-based permissions (RBAC), rate limiting, and immutable audit logs.

## 2. Layered Backend Structure

```
backend/app/
├── api/v1/          # Versioned REST endpoints
├── core/            # Config, DB, security, caching, logging, pagination, exceptions
├── models/          # SQLAlchemy ORM models
├── schemas/         # Pydantic v2 DTOs
├── services/        # Transactional business logic & audit logging
├── ml/              # Forecasting, anomaly detection, optimization engines
└── tasks/           # Background jobs & alert evaluators
```

## 3. Frontend Workspace Design

The React + TypeScript frontend follows a high-density, low-noise enterprise workspace model:
- Persistent left module navigation rail grouped by domain (Operations, Supply & Inventory, Logistics, Intelligence, Administration).
- Top organization context switcher, global search, and live notification bell.
- Purpose-built operational tables, detail drawers, and analytical views connected directly to `/api/v1` endpoints.
