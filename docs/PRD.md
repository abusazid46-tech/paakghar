# PAAKGHAR (পাকঘৰ) — Product Requirements Document (PRD)

**Product**: PAAKGHAR (পাকঘৰ) — *The Complete Restaurant Operating System*  
**Tagline**: *From the First Order to the Final Payment.*  
**Parent Company**: Jajabor AI  
**Primary Launch Geography**: Assam & Northeast India (expanding Pan-India & globally)

## 1. Vision & Objectives
PAAKGHAR is a multi-tenant Restaurant Management & Operations SaaS that unifies customer QR self-ordering, manual POS, Kitchen Display System (KDS), Waiter service coordination, GST-compliant billing & split payments, ingredient-level inventory & recipes, CRM & loyalty, analytics & AI intelligence, and Jajabor AI Super Admin SaaS governance.

## 2. Target Segments
- Dine-in restaurants & family restaurants
- Cafes & bakeries
- Quick-service restaurants (QSR) & food courts
- Cloud kitchens
- Multi-branch restaurant chains

## 3. Core User Personas & Interfaces
1. **Customer (QR PWA)**: Scans table QR, browses restaurant-branded digital menu (Veg/Non-Veg/Egg, variants, add-ons), places orders, tracks live status, calls waiter / requests water / bill, splits bill, pays online, submits feedback.
2. **Restaurant Owner / Manager (Dashboard)**: Monitors real-time revenue, orders, tables, low-stock alerts; manages branches, staff, menu, inventory, recipes, suppliers, CRM, analytics, and subscription billing.
3. **Cashier / POS Operator (POS)**: Fast touch-friendly manual order entry (Dine-in, Takeaway, Delivery), QR order visibility, hold/resume, table merge/transfer, discounts, coupons, GST & service charge calculation, split/partial payments, refunds, receipt printing, cash reconciliation.
4. **Kitchen Staff (KDS)**: Station-routed tickets (Main, Tandoor, Chinese, Beverage, Dessert, Bakery), preparation timers, item-level status transitions (`NEW -> ACCEPTED -> PREPARING -> READY -> SERVED / CANCELLED`), sound alerts.
5. **Waiter (Waiter View)**: Floor plan & table occupancy, assigned tables, QR order & ready-for-service notifications, customer assistance requests, serve confirmation, table transfer/merge.
6. **Jajabor AI Super Admin (Super Admin Panel)**: Platform-wide tenant onboarding, verification, suspension, subscription plans (Starter ₹499/mo, Professional ₹999/mo, Enterprise ₹2,499/mo, 14-day trial), feature flags, branch/user/storage limits, SaaS revenue & system health.

## 4. Non-Functional Requirements
- **Strict Multi-Tenant Isolation**: `tenant_id` on all tenant-owned records, PostgreSQL RLS, server-derived tenant context, branch-level RBAC.
- **Financial Integrity**: Decimal arithmetic (`NUMERIC(12,2)`), immutable financial & stock ledgers, idempotency keys, webhook signature verification.
- **Real-Time Sync**: Authenticated WebSockets with transactional outbox / reliable event bus.
- **Offline-Resilient PWA**: App shell caching, offline POS draft queue with client idempotency keys, explicit sync state (never falsify kitchen delivery).

