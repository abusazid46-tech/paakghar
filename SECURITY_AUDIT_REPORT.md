# PAAKGHAR (পাকঘৰ) — Security Audit Report

**Audit Date**: 2026-11-28

| Area | Control Implemented | Status | Notes |
|---|---|---|---|
| **Password Storage** | `bcrypt` (`rounds=12`) | **PASS** | Verified in `core/security.py` |
| **JWT & Sessions** | Access JWT + SHA-256-hashed rotating `RefreshSession` | **PASS** | Revoked on logout & password reset |
| **Password Reset** | Single-use 15-min `PasswordResetToken` | **PASS** | Non-enumerating `/forgot-password` response |
| **Multi-Tenant Isolation** | Server-derived `TenantContext` + PostgreSQL RLS migration | **PASS (App) / BLOCKED (Live PG)** | 3-tenant REST & UUID substitution verified |
| **RBAC & Station Scoping** | `require_permission(...)`, `UserBranchAccess`, `assigned_station_id` | **PASS** | Waiter/Kitchen/Owner/SuperAdmin verified |
| **Rate Limiting** | `slowapi` (Redis in prod/staging, HTTP 429 handler) | **PASS** | Applied to auth & registration endpoints |
| **Payment Webhooks** | HMAC-SHA256 verification + `PaymentWebhookEvent` idempotency | **PASS** | Verified for Razorpay & Cashfree adapters |
| **Secrets Management** | `.env.example` only; no `.env` or secrets in git | **PASS** | Verified via repository scan |
| **Production Docs** | OpenAPI `/docs` & `/redoc` disabled when `APP_ENV=production` | **PASS** | Configured in `main.py` |

