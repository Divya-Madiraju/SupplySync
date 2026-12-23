# SupplySync Security & Compliance Architecture

## 1. Authentication & Session Security
- **Password Hashing**: Argon2id (`pwdlib[argon2]`) with per-user salts.
- **JWT Refresh Rotation**: Short-lived access tokens paired with database-tracked `refresh_sessions` (`jti` revocation checks on `/auth/refresh` and `/auth/logout`).
- **Session Isolation**: Token claims embed `sub` (`user_id`), `org_id` (`organization_id`), and `jti`.

## 2. Multi-Tenant Isolation
- Every domain table includes a non-null `organization_id` foreign key and composite indexes.
- Every service layer filters queries and updates strictly by `current_user.organization_id`.
- Cross-tenant object lookups intentionally fail closed with HTTP `404 Not Found` (never returning foreign metadata or enumerating foreign IDs).

## 3. Role-Based Access Control (RBAC)
- Permissions follow `<module>:<verb>` conventions (e.g., `orders:read`, `orders:write`, `orders:fulfill`, `planning:write`, `warehouses:write`, `audit:read`, `notifications:write`, `automation:write`, `workflows:approve`).
- Enforced server-side via `require_permissions(...)` FastAPI dependencies on all domain routes.
- Segregated approval workflows forbid self-approval where dual-control rules are configured.

## 4. Sensitive Exports & Formula Injection Prevention
- Audit exports (`GET /api/v1/organizations/audit-logs/export`) enforce `audit:read` + strict `organization_id` scoping.
- CSV cells beginning with `=`, `+`, `-`, `@`, `\t`, or `\r` are escaped with a leading single quote (`'`) via `sanitize_csv_cell()` to neutralize spreadsheet formula injection.
- Every export writes response provenance headers (`X-Export-Generated-At`, `X-Organization-Id`) and appends a self-auditing `audit.exported` entry into `audit_logs`.

## 5. Outbound Webhooks & Background Worker Controls
- Webhook registration rejects loopback, link-local, and private RFC-1918 targets to mitigate SSRF.
- Deliveries include HMAC-SHA256 signatures (`X-SupplySync-Signature`, `X-SupplySync-Timestamp`).
- Background workers track `correlation_id`, idempotency keys, lease expirations, and dead-letter queue states without exposing secrets in structured logs.

## 6. Immutable Audit Trail Posture
- Security, identity, RBAC, procurement, order fulfillment, S&OP, labor, and audit export events append rows to `audit_logs` (`record_audit_event`).
- No API endpoint exposes `PUT`, `PATCH`, or `DELETE` on `audit_logs`.
