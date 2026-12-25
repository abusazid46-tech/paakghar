# PAAKGHAR (পাকঘৰ) — Operational Workflows

## End-to-End Dine-In QR Lifecycle
1. **QR Scan**: Customer scans table QR -> `POST /api/v1/qr/resolve` validates token and opens/joins active `TableSession`.
2. **Menu & Ordering**: Customer browses `GET /api/v1/public/menu/{slug}` and submits `POST /api/v1/public/orders` with `idempotency_key`.
3. **KDS Routing**: Backend snapshots prices, creates `Order` + `OrderItem`s, and routes items to `KitchenStation`s (`KitchenTicket`).
4. **Preparation & Service**: Kitchen accepts ticket & marks items `READY` -> Waiter receives `order.ready` notification and marks `SERVED`.
5. **Billing & Split Settlement**: Customer requests bill -> `POST /api/v1/invoices` generates consolidated GST invoice -> `POST /api/v1/payments/create` processes cash/UPI/card/gateway split payments.
6. **Closure & Inventory**: On full settlement (`balance_due == 0`), `TableSession` closes, `DiningTable` becomes `available`, recipe BOM ingredients are deducted in `StockMovement`, and CRM/Loyalty points are updated.

