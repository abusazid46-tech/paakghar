# PAAKGHAR (পাকঘৰ) — Database Schema Design

All primary keys are **UUID** (`uuid.uuid4`). All tenant-owned tables include `tenant_id` (indexed, FK to `tenants.id`) and timestamps (`created_at`, `updated_at`). Monetary values use `NUMERIC(12, 2)`.

## Domain Groups & Tables

### SaaS & Platform
- `subscription_plans`: `id, code (STARTER|PROFESSIONAL|ENTERPRISE), name, price_monthly, price_yearly, max_branches, max_users, max_storage_mb, trial_days, features_json, is_active`
- `tenants`: `id, name, slug, brand_name_assamese, logo_url, primary_color, status (pending|trial|active|suspended), gstin, fssai_license, currency, timezone`
- `subscriptions`: `id, tenant_id, plan_id, billing_cycle, status, trial_ends_at, current_period_start, current_period_end`
- `subscription_transactions`: `id, tenant_id, subscription_id, amount, status, gateway_ref, paid_at`
- `feature_flags`: `id, key, description, default_enabled, tenant_overrides_json`
- `branches`: `id, tenant_id, name, code, address, city, state, phone, gstin_override, is_active, settings_json`

### Identity & RBAC
- `users`: `id, tenant_id (nullable for super_admin), email, phone, full_name, password_hash, is_super_admin, is_active`
- `roles`: `id, tenant_id (nullable for system roles), name, code, description, is_system`
- `permissions`: `id, code, module, description`
- `role_permissions`: `role_id, permission_id`
- `user_roles`: `id, user_id, role_id, tenant_id`
- `user_branch_access`: `id, user_id, branch_id, tenant_id`
- `refresh_sessions`: `id, user_id, token_hash, expires_at, revoked_at`

### Restaurant Floor & QR
- `floor_sections`: `id, tenant_id, branch_id, name, sort_order`
- `dining_tables`: `id, tenant_id, branch_id, section_id, table_number, capacity, status (available|occupied|bill_requested|reserved), assigned_waiter_id`
- `qr_codes`: `id, tenant_id, branch_id, table_id, token, is_active, scan_count`
- `table_sessions`: `id, tenant_id, branch_id, table_id, status (active|bill_requested|settled|closed), opened_at, closed_at, guest_count, notes`
- `session_guests`: `id, tenant_id, session_id, display_name, phone`

### Menu & Catalog
- `menu_categories`: `id, tenant_id, branch_id (nullable=all), name, name_assamese, sort_order, is_active`
- `menu_items`: `id, tenant_id, category_id, name, name_assamese, description, dietary_type (veg|non_veg|egg), base_price, tax_rate, kitchen_station_id, image_url, is_available, sort_order`
- `menu_variants`: `id, tenant_id, menu_item_id, name, price_delta, is_available`
- `modifier_groups`: `id, tenant_id, name, min_select, max_select, is_required`
- `modifiers`: `id, tenant_id, group_id, name, price, is_available`
- `menu_item_modifier_groups`: `menu_item_id, modifier_group_id`
- `menu_availability`: `id, tenant_id, branch_id, menu_item_id, is_available`

### Orders & Kitchen (KDS)
- `orders`: `id, tenant_id, branch_id, table_session_id, table_id, customer_id, order_number, order_type (dine_in|takeaway|pickup|delivery), source (qr|pos|waiter), status (NEW|ACCEPTED|PREPARING|READY|SERVED|CANCELLED), is_held, subtotal, discount_amount, tax_amount, service_charge, total_amount, notes, idempotency_key`
- `order_items`: `id, tenant_id, order_id, menu_item_id, variant_id, item_name_snapshot, variant_name_snapshot, unit_price_snapshot, quantity, line_total, kitchen_station_id, status, notes`
- `order_item_modifiers`: `id, tenant_id, order_item_id, modifier_id, name_snapshot, price_snapshot`
- `order_status_history`: `id, tenant_id, order_id, from_status, to_status, changed_by_user_id, reason, created_at`
- `kitchen_stations`: `id, tenant_id, branch_id, name, code (MAIN|TANDOOR|CHINESE|BEVERAGE|DESSERT|BAKERY), printer_config_json, is_active`
- `kitchen_tickets`: `id, tenant_id, branch_id, order_id, station_id, ticket_number, status, accepted_at, ready_at`
- `kitchen_ticket_items`: `id, tenant_id, ticket_id, order_item_id, status`

### Billing & Payments (Immutable Ledger)
- `tax_rules`: `id, tenant_id, branch_id, name, cgst_rate, sgst_rate, igst_rate, service_charge_rate, is_default`
- `discounts`: `id, tenant_id, name, code, discount_type (percentage|flat), value, is_active`
- `invoices`: `id, tenant_id, branch_id, table_session_id, order_id, invoice_number, customer_id, subtotal, discount_total, cgst_total, sgst_total, service_charge_total, grand_total, paid_total, balance_due, status (draft|issued|partially_paid|paid|void|refunded), gstin_restaurant, gstin_customer, finalized_at`
- `invoice_items`: `id, tenant_id, invoice_id, description, quantity, unit_price, tax_rate, line_total`
- `payments`: `id, tenant_id, branch_id, invoice_id, table_session_id, method (upi|cash|card|razorpay|cashfree|other), amount, status (INITIATED|PENDING|SUCCESS|FAILED|REFUNDED|PARTIALLY_REFUNDED), gateway_order_id, gateway_payment_id, reference_number, paid_at`
- `payment_allocations`: `id, tenant_id, payment_id, invoice_id, amount`
- `refunds`: `id, tenant_id, payment_id, invoice_id, amount, reason, status, processed_by_user_id`
- `payment_webhook_events`: `id, provider, event_id, signature_verified, payload_json, processed_at`

### Inventory, Recipes & Purchasing
- `ingredients`: `id, tenant_id, branch_id, name, category, unit (g|kg|ml|l|pcs), current_stock, reorder_level, cost_per_unit, expiry_date`
- `stock_movements`: `id, tenant_id, branch_id, ingredient_id, movement_type (opening|purchase|consumption|adjustment|wastage|refund_return), quantity_delta, unit_cost, reference_type, reference_id, notes, created_by_user_id, created_at` *(Immutable)*
- `recipes`: `id, tenant_id, menu_item_id, variant_id, notes`
- `recipe_ingredients`: `id, tenant_id, recipe_id, ingredient_id, quantity_required`
- `suppliers`: `id, tenant_id, name, contact_person, phone, email, gstin, address`
- `purchase_orders`: `id, tenant_id, branch_id, supplier_id, po_number, status (draft|ordered|received|cancelled), total_amount, ordered_at, received_at`
- `purchase_order_items`: `id, tenant_id, purchase_order_id, ingredient_id, quantity, unit_cost, received_quantity`
- `goods_receipts`: `id, tenant_id, branch_id, purchase_order_id, received_by_user_id, notes, received_at`
- `wastage_records`: `id, tenant_id, branch_id, ingredient_id, quantity, reason, cost_loss, recorded_by_user_id, created_at`

### CRM, Loyalty & System
- `customers`: `id, tenant_id, phone, full_name, email, preferences_json, total_orders, lifetime_value, consent_whatsapp, opt_out`
- `loyalty_accounts`: `id, tenant_id, customer_id, points_balance, tier`
- `loyalty_transactions`: `id, tenant_id, loyalty_account_id, points_delta, reason, reference_id, created_at`
- `coupons`: `id, tenant_id, code, discount_type, value, min_order_amount, max_uses, used_count, expires_at, is_active`
- `campaigns`: `id, tenant_id, name, channel (whatsapp|sms|email), message_template, target_segment, status, sent_count`
- `notifications`: `id, tenant_id, branch_id, target_role, target_user_id, title, body, event_type, is_read`
- `audit_logs`: `id, tenant_id, user_id, action, entity_type, entity_id, details_json, ip_address, created_at`
- `support_tickets`: `id, tenant_id, user_id, subject, description, priority, status (open|in_progress|resolved)`
- `idempotency_records`: `id, tenant_id, key, endpoint, response_status, response_body_json, created_at`

