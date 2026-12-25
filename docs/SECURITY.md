# PAAKGHAR (পাকঘৰ) — Security Architecture

1. **Multi-Tenant Isolation**: Every tenant-owned table enforces `tenant_id`. Authenticated routes derive `tenant_id` solely from verified JWT claims (`TenantContext`). Public QR routes resolve `tenant_id` server-side from cryptographically random `QRCode.token` records.
2. **Authentication & Passwords**: Bcrypt (`rounds=12`) password hashing; JWT access tokens + rotating SHA-256-hashed `RefreshSession` records with revocation.
3. **RBAC & Branch Access**: Permission checks via `require_permission(...)` and branch-level scoping via `UserBranchAccess`.
4. **Financial Integrity**: Decimal `NUMERIC(12,2)` arithmetic, immutable `Invoice`/`Payment`/`StockMovement` ledgers, server-side price & tax calculation, HMAC-SHA256 webhook signature verification, and `PaymentWebhookEvent` idempotency.
5. **Production Hardening**: OpenAPI `/docs` and `/redoc` disabled when `APP_ENV=production`. Secrets loaded strictly via environment variables (`.env.example`).

