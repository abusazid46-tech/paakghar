# PAAKGHAR (পাকঘৰ) — Implementation Plan

## Phase 1: Foundation
- FastAPI app scaffold, config, logging, health checks (`/health`, `/api/v1/health`).
- SQLAlchemy 2.0 async + Alembic migrations + PostgreSQL RLS migration script.
- Multi-tenant context, JWT auth, Argon2/bcrypt password hashing, RBAC permissions, branch access.
- Restaurant onboarding endpoint & seed script (Super Admin + Subscription Plans + Demo Restaurant).
- Automated tests: auth, RBAC, cross-tenant isolation.

## Phase 2: Restaurant Operations
- Floor sections, dining tables, secure QR token generation & public resolution.
- Menu categories, items (veg/non-veg/egg), variants, modifiers, branch availability.
- Table sessions, customer QR ordering, POS manual ordering, hold/resume, table transfer/merge.

## Phase 3: Kitchen & Service
- Configurable kitchen stations & automatic item routing.
- KDS ticket lifecycle (`NEW -> ACCEPTED -> PREPARING -> READY -> SERVED / CANCELLED`).
- Waiter notifications, assistance requests, serve confirmation.
- Authenticated WebSocket server + real-time event broadcasting.

## Phase 4: Billing & Payments
- Tax rules (CGST/SGST/Service Charge), discounts, consolidated table invoicing.
- Split & partial payments, Razorpay/Cashfree sandbox adapters, webhook signature verification & idempotency.
- Automatic table session closure upon full settlement, refunds & audit logs.

## Phase 5: Business Management
- Ingredients, immutable stock movements, recipe BOMs, automatic consumption on order completion.
- Suppliers, purchase orders, goods receipts, wastage tracking, low-stock alerts.
- CRM customers, loyalty points & redemption, coupons, WhatsApp/SMS/Email campaign adapters.

## Phase 6: Intelligence
- Daily/hourly/branch/item/category sales analytics, tax/discount/refund reports, food cost & profit estimates.
- CSV export & printable reports.
- Explainable AI intelligence service (demand forecasting, low-stock prediction, menu engineering matrix).

## Phase 7: SaaS Administration
- Super Admin panel APIs & UI: tenant verification/suspension/activation, configurable plans, branch/user limits, feature flags, support tickets, SaaS MRR/ARR dashboard.

## Phase 8: Production & Frontend Excellence
- Next.js 15 TypeScript + Tailwind CSS PWA with PAAKGHAR brand system (`#123D32` Forest Green, `#F4EBDD` Cream, `#C18A50` Copper Gold, `#202923` Charcoal).
- Complete functional interfaces: Landing/Login/Onboarding, Customer QR PWA, Owner Dashboard, POS, KDS, Waiter, Inventory/CRM, Analytics, Super Admin.
- Service worker, offline POS draft queue with idempotency, ESC/POS thermal receipt & KOT print templates.
- Dockerfiles, `docker-compose.yml`, security/deployment docs, full end-to-end test suite.

