# PAAKGHAR (পাকঘৰ) — Technical Architecture

## 1. Architectural Style
**Modular Monolith** with strict module boundaries, clean dependency injection, and asynchronous event coordination.

```
[Next.js 15 PWA Frontend]  <-- REST (/api/v1) + WebSockets (/api/v1/ws) -->  [FastAPI Backend]
                                                                                  |
                                            +-------------------------------------+-------------------------------------+
                                            |                                     |                                     |
                                    [PostgreSQL + RLS]                     [Redis Pub/Sub & Cache]              [Celery Workers]
```

## 2. Backend Architecture (`backend/app/`)
- **`core/`**: Configuration (`pydantic-settings`), JWT & password security (`argon2`/`bcrypt` + `PyJWT`), async SQLAlchemy 2.0 engine & session management, `TenantContext` middleware/dependencies, RBAC permission checker, WebSocket connection manager, transactional outbox dispatcher.
- **`modules/`**: Domain-isolated modules (`authentication`, `tenants`, `subscriptions`, `branches`, `users`, `roles`, `tables`, `qr_codes`, `table_sessions`, `menu`, `orders`, `pos`, `kitchen`, `waiters`, `billing`, `payments`, `inventory`, `recipes`, `suppliers`, `purchasing`, `customers`, `loyalty`, `marketing`, `analytics`, `notifications`, `audit`).
- **`integrations/`**: Adapter interfaces + sandbox implementations for Razorpay, Cashfree, WhatsApp Business Cloud API, SMTP Email, SMS, and ESC/POS Thermal Printer Bridge.

## 3. Multi-Tenancy & Security Model
1. **Authenticated Routes**: `tenant_id` and `user_id` are extracted exclusively from verified JWT claims and validated against active DB state (`tenants.status == 'active'`).
2. **Branch Access Control**: Staff users are bound to specific branches via `user_branch_access` (owners/admins have wildcard branch access within their tenant).
3. **Public QR Routes**: QR tokens are HMAC-signed or cryptographically random tokens resolved server-side to `(tenant_id, branch_id, table_id)`. Client-supplied `tenant_id` is never trusted.
4. **PostgreSQL Row-Level Security (RLS)**: Alembic migrations include RLS policies on tenant-scoped tables using `app.current_tenant_id`, providing defense-in-depth alongside application-layer `tenant_id` filtering.

## 4. Real-Time Event Flow
1. Business mutation commits to DB and writes an event record (transactional outbox / post-commit hook).
2. Event is broadcast via WebSocket manager (and Redis Pub/Sub when Redis is enabled) to authorized `(tenant_id, branch_id)` channels.
3. Clients deduplicate by `event_id` and reconcile state on reconnect.

