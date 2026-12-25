# PAAKGHAR (পাকঘৰ) — API Contracts (`/api/v1`)

All authenticated endpoints require `Authorization: Bearer <access_token>`. Tenant context is derived from the verified JWT.

## Authentication & Onboarding
- `POST /api/v1/auth/register-restaurant` — Onboards a new tenant, default branch, owner user, default roles, and 14-day trial subscription.
- `POST /api/v1/auth/login` — Email/phone + password login returning access & refresh tokens.
- `POST /api/v1/auth/refresh` — Rotate refresh token.
- `POST /api/v1/auth/logout` — Revoke refresh session.
- `GET /api/v1/auth/me` — Current user, tenant, branch access, and permissions.

## Branches, Staff & RBAC
- `GET/POST /api/v1/branches` — List/create branches (enforces plan `max_branches`).
- `GET/POST /api/v1/users` — List/create staff users with role & branch assignments (enforces plan `max_users`).
- `GET /api/v1/roles` — List roles & permissions.

## Tables, QR & Public Customer Ordering
- `GET/POST /api/v1/tables` — List/create dining tables & floor sections.
- `POST /api/v1/tables/{id}/qr` — Generate/regenerate secure QR token for table.
- `POST /api/v1/qr/resolve` — Public: validates QR token, returns restaurant branding, table info, and opens/joins active `table_session`.
- `GET /api/v1/public/menu/{slug}` — Public: returns restaurant-branded menu, categories, items, variants, modifiers.
- `POST /api/v1/public/orders` — Public (QR session token): submit customer order with idempotency key.
- `POST /api/v1/public/sessions/{session_id}/assistance` — Call waiter / request water / request bill.

## Menu Management
- `GET/POST/PATCH/DELETE /api/v1/menu/categories`
- `GET/POST/PATCH/DELETE /api/v1/menu/items`
- `POST /api/v1/menu/items/{id}/variants`
- `GET/POST /api/v1/menu/modifier-groups`

## Orders & POS
- `POST /api/v1/orders` — Create order (QR, POS, or Waiter) with price snapshots & automatic KDS station routing.
- `GET /api/v1/orders` — Filter by branch, status, type, session.
- `GET /api/v1/orders/{id}` — Full order detail + status history.
- `PATCH /api/v1/orders/{id}/status` — Validated state transition.
- `POST /api/v1/pos/orders/{id}/hold` & `/resume`
- `POST /api/v1/tables/{id}/transfer` & `/merge`

## Kitchen Display System (KDS) & Waiters
- `GET/POST /api/v1/kitchen/stations`
- `GET /api/v1/kitchen/tickets` — Active tickets per station.
- `POST /api/v1/kitchen/tickets/{id}/accept`
- `PATCH /api/v1/kitchen/tickets/{id}/items/{item_id}/status`
- `GET /api/v1/waiters/notifications` & `POST /api/v1/waiters/orders/{id}/serve`

## Billing & Payments
- `POST /api/v1/invoices` — Generate consolidated GST invoice for a table session or order.
- `GET /api/v1/invoices/{id}`
- `POST /api/v1/payments/create` — Record cash/UPI/card or initiate Razorpay/Cashfree payment.
- `POST /api/v1/payments/webhook/{provider}` — Signature-verified, idempotent webhook handler.
- `POST /api/v1/payments/{id}/refund` — Authorized refund workflow.

## Inventory, Recipes, Purchasing & CRM
- `GET/POST /api/v1/inventory/ingredients`
- `POST /api/v1/inventory/adjustments` & `/wastage`
- `GET/POST /api/v1/recipes`
- `GET/POST /api/v1/suppliers` & `/purchase-orders` & `/purchase-orders/{id}/receive`
- `GET/POST /api/v1/customers` & `/coupons` & `/campaigns`

## Analytics, AI & Super Admin
- `GET /api/v1/analytics/overview`, `/sales`, `/inventory`
- `GET /api/v1/ai/recommendations` — Explainable forecasting, menu profitability & low-stock predictions.
- `GET/POST/PATCH /api/v1/admin/tenants`, `/admin/plans`, `/admin/support-tickets`, `/admin/health`
- `WS /api/v1/ws` — Authenticated real-time event stream.

