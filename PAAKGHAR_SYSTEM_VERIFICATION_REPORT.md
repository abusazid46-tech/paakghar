# PAAKGHAR (পাকঘৰ) — Complete System Verification & Production Readiness Audit

**Audit Date**: 2026-11-28  
**Audited Repository**: `C:\Users\sonow\.gemini\antigravity\scratch\paakghar`  
**Environment**: Windows, Python 3.11.9, Node.js v24.18.0, SQLite (`aiosqlite` — PostgreSQL/Docker/Redis not installed in local environment)

---

## A. Executive Summary
PAAKGHAR is a **genuinely functional modular monolith** with real database persistence, server-side financial calculations, multi-tenant isolation at the application layer, and a compiled Next.js 15 PWA frontend. It is **not** a static prototype.

However, it is **not yet ready for unrestricted commercial production** because:
1. **Alembic migrations & PostgreSQL RLS policies** have not been generated or executed against PostgreSQL (`backend/alembic/versions/` is empty; local dev uses `Base.metadata.create_all` on SQLite).
2. **External integrations** (Cashfree, SMTP Email, SMS) are empty directories, and Razorpay/WhatsApp/ESC-POS hardware have only been verified in software/sandbox mode.
3. **API rate limiting** and **password reset** are not yet implemented, and **Celery workers** (`backend/app/workers/`) are empty.

**Suitability**: Suitable for **controlled local/staging pilot validation** once PostgreSQL + Alembic migrations and API rate limiting are added.

---

## B. System Inventory
- **Frontend**: Next.js `15.5.29` (React `19.0.0`, TypeScript `5.7.0`, Tailwind CSS `4.0.0`, `lucide-react` `0.460.0`), PWA (`manifest.json`, `sw.js`), offline POS draft queue (`localStorage` + idempotency keys).
- **Backend**: FastAPI `0.165.0`, Uvicorn `0.55.0`, SQLAlchemy `2.1.9` (async), Pydantic `2.14.4`, PyJWT `2.15.1`, bcrypt `4.3.0`, `qrcode` `8.2`.
- **Database & Queue**: `asyncpg` & `alembic` `1.20.1` installed (`versions/` empty); `redis` `5.3.1` & `celery` `5.7.0` installed (`workers/` empty).
- **Deployment**: `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `.env.example` (no `.env` or secrets committed).

---

## C. Module Verification Matrix

| Module | Status | Evidence | Critical Issues / Notes |
|---|---|---|---|
| **Authentication** | **PARTIAL** | `test_phase1_foundation.py` & `audit_runner.py` | Registration, login, bcrypt, JWT + refresh rotation, logout PASS. Password reset (`/forgot-password`) not implemented. |
| **Multi-tenancy** | **PARTIAL** | `audit_runner.py` (3-Tenant A/B/C test) | App-layer isolation & RBAC PASS across REST & UUID substitution. PostgreSQL RLS policies not yet in Alembic migrations. |
| **QR Ordering** | **PASS** | `audit_runner.py` & live Khorika test | SVG QR generation, `/qr/resolve`, public menu, cart, idempotent order submission PASS. |
| **POS** | **PARTIAL** | `pos/page.tsx` & `orders/router.py` | Dine-in/takeaway/delivery, hold/resume, offline draft sync, split payment PASS. Table merge endpoint (`/tables/{id}/merge`) not implemented (only `/transfer` exists). |
| **Kitchen (KDS)** | **PARTIAL** | `audit_runner.py` & `kds/page.tsx` | Multi-station routing, item-level status, auto-ready aggregation PASS. Any `kitchen:operate` user in tenant can update any station's ticket. |
| **Waiter** | **PASS** | `audit_runner.py` & `waiter/page.tsx` | Floor plan, ready notifications, assistance alerts, serve confirmation, RBAC restrictions PASS. |
| **Billing** | **PASS** | `audit_runner.py` & `dashboard/page.tsx` | Consolidated table invoices, CGST/SGST calculation, price snapshots, Dashboard **Bill & Pay** PASS. |
| **Payments** | **PARTIAL** | `test_e2e_lifecycle.py` & `audit_runner.py` | Cash/UPI/Card, split/partial settlement, HMAC webhook verification & idempotency, refunds PASS. Live Razorpay/Cashfree gateways BLOCKED (no credentials). |
| **Inventory** | **PASS** | `test_e2e_lifecycle.py` & `audit_runner.py` | Ingredients, immutable `StockMovement` ledger, BOM auto-deduction (`2000g -> 1800g`), POs, wastage PASS. |
| **CRM** | **PASS** | `customers/router.py` & `test_e2e_lifecycle.py` | Customer profiles, loyalty accrual on settlement, coupons, opt-out-aware campaigns PASS. Loyalty redemption endpoint not exposed in UI. |
| **Analytics** | **PASS** | `audit_runner.py` & `analytics/router.py` | Real DB-computed KPIs (`₹514.50` matched), CSV export, explainable AI recommendations PASS. |
| **Super Admin** | **PASS** | `test_e2e_lifecycle.py` & `admin/page.tsx` | Tenant listing/activation/suspension, configurable plans, RBAC block for non-super-admins PASS. |
| **PWA & Offline** | **PARTIAL** | `manifest.json`, `sw.js`, `lib/api.ts` | Manifest, SW shell cache, offline POS queue with idempotency implemented; browser offline sync not E2E-tested in Playwright. |
| **Printing** | **BLOCKED** | `escpos.py` & `pos/page.tsx` | ESC/POS text formatter & `window.print()` exist; physical thermal printer hardware unavailable. |
| **Security** | **PARTIAL** | Code scan & `audit_runner.py` | Bcrypt, JWT, RBAC, tenant isolation, HMAC webhooks PASS. Missing API rate limiting (`slowapi`) & CSP headers. |
| **Performance** | **PARTIAL** | `audit_runner.py` (SQLite benchmark) | 0 errors up to 50 concurrent requests in-process; PostgreSQL + Redis staging load test BLOCKED (no local Postgres/Docker). |

---

## D. End-to-End 25-Step Workflow Result (`PAAKGHAR TEST RESTAURANT`)
- **Steps Executed**: 25 / 25 (`audit_runner.py`)
- **Passed**: 25 | **Failed**: 0 | **Blocked**: 0 (using isolated SQLite + sandbox payment mode)
- **Database & API Evidence**:
  - Created `PAAKGHAR TEST RESTAURANT` (`Guwahati Test Branch`), Tables `Table 01`–`Table 03`, and 5 menu items (*Chicken Biryani ₹220*, *Veg Fried Rice ₹150*, *Butter Naan ₹40*, *Paneer Butter Masala ₹190*, *Cold Drink ₹40*).
  - Customer scanned `Table 01` QR, ordered *Chicken Biryani* + *Cold Drink* (`₹273.00` incl. 5% GST) → routed to `Main Kitchen` & `Beverage Counter` → accepted → `PREPARING` → `READY` → waiter notified → `SERVED`.
  - Second order (*Butter Naan* + *Paneer Butter Masala*, `₹241.50`) attached to same session → consolidated invoice **`INV-6F4DC5E7`** (`Subtotal: ₹490.00`, `Grand Total: ₹514.50`).
  - Partial Cash (`₹200.00`, balance `₹314.50`) + UPI (`₹314.50`, `status: paid`, balance `₹0.00`).
  - Chicken inventory deducted `2000.0g -> 1800.0g`; Analytics Overview reported `₹514.50`.

---

## E. Security, Database & Code Quality Findings
- **Empty Directories**: `backend/app/workers/`, `backend/app/integrations/cashfree/`, `email/`, `sms/`.
- **Database**: `alembic/versions/` is empty; `Base.metadata.create_all` handles schema creation in dev, which is unsafe for production migrations or PostgreSQL RLS enforcement.
- **No Hardcoded Secrets or Mocked Analytics**: Verified via repository-wide `Select-String` scan.

---

## F. Performance Benchmark (Isolated In-Process SQLite)
- **10 concurrent requests**: `p50 = 200.4 ms`, `p95 = 228.5 ms`, `p99 = 228.5 ms`, `errors = 0`
- **25 concurrent requests**: `p50 = 637.4 ms`, `p95 = 734.7 ms`, `p99 = 744.5 ms`, `errors = 0`
- **50 concurrent requests**: `p50 = 733.7 ms`, `p95 = 1161.5 ms`, `p99 = 1168.1 ms`, `errors = 0`

---

## G. Outstanding Issues (Prioritized)
- **P0 (Critical)**: None in core tenant isolation or financial ledger arithmetic in tested scope; however, **PostgreSQL Alembic migrations + RLS** must be applied before multi-tenant production deployment.
- **P1 (High)**: Add API rate limiting (`slowapi` / Redis) on `/auth/login` and `/public/*`; implement Cashfree, SMTP Email, and SMS adapters; implement Celery background worker tasks.
- **P2 (Medium)**: Implement `/auth/forgot-password`, `/tables/{id}/merge`, station-scoped kitchen permissions, and loyalty point redemption UI.
- **P3 (Low)**: Add Playwright browser E2E tests for mobile viewports (`360px`–`1920px`) and offline POS sync; test physical ESC/POS printer bridge.

---

## H. Production Readiness Decision
**Selected Decision**: **3. DEVELOPMENT COMPLETE — Requires integration or external validation**

**Justification**: All core restaurant operations, multi-tenant isolation, financial invoicing, split payments, inventory deduction, analytics, and the Next.js PWA frontend are implemented and verified end-to-end. Commercial production launch requires PostgreSQL + Alembic RLS migrations, API rate limiting, live payment/messaging credentials, and hardware printer testing.

