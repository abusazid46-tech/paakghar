"""Enable PostgreSQL Row-Level Security (RLS) policies on all tenant-scoped tables.

Revision ID: 0002_postgres_rls
Revises: ffe270d86ea1
Create Date: 2026-11-28

Note:
    users.assigned_station_id and password_reset_tokens are already created in
    revision ffe270d86ea1_initial_schema.py. This migration exclusively manages
    PostgreSQL RLS policies for tenant isolation.
"""
from typing import Sequence, Union
from alembic import op

revision: str = "0002_postgres_rls"
down_revision: Union[str, None] = "ffe270d86ea1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_SCOPED_TABLES = [
    "branches",
    "floor_sections",
    "dining_tables",
    "qr_codes",
    "table_sessions",
    "session_guests",
    "menu_categories",
    "menu_items",
    "menu_variants",
    "modifier_groups",
    "modifiers",
    "menu_availability",
    "kitchen_stations",
    "kitchen_tickets",
    "kitchen_ticket_items",
    "orders",
    "order_items",
    "order_item_modifiers",
    "order_status_history",
    "tax_rules",
    "discounts",
    "invoices",
    "invoice_items",
    "payments",
    "payment_allocations",
    "refunds",
    "ingredients",
    "stock_movements",
    "recipes",
    "recipe_ingredients",
    "suppliers",
    "purchase_orders",
    "purchase_order_items",
    "goods_receipts",
    "wastage_records",
    "customers",
    "loyalty_accounts",
    "loyalty_transactions",
    "coupons",
    "campaigns",
    "notifications",
    "support_tickets",
    "idempotency_records",
]


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for tbl in TENANT_SCOPED_TABLES:
            op.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"""
                CREATE POLICY tenant_isolation_policy ON {tbl}
                USING (
                    current_setting('app.current_tenant_id', true) IS NULL
                    OR current_setting('app.current_tenant_id', true) = ''
                    OR tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
                );
                """
            )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for tbl in TENANT_SCOPED_TABLES:
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_policy ON {tbl};")
            op.execute(f"ALTER TABLE {tbl} DISABLE ROW LEVEL SECURITY;")
