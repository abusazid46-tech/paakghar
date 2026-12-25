"""Role-Based Access Control (RBAC) permission dependencies and default role definitions."""
from typing import Callable
from fastapi import Depends, HTTPException, status

from app.core.tenant_context import TenantContext, require_tenant_context


DEFAULT_PERMISSIONS = [
    ("branches:read", "branches", "View branches"),
    ("branches:write", "branches", "Create and update branches"),
    ("users:read", "users", "View staff users"),
    ("users:write", "users", "Create and manage staff users"),
    ("tables:read", "tables", "View tables and floor plan"),
    ("tables:write", "tables", "Manage tables and QR codes"),
    ("menu:read", "menu", "View menu items"),
    ("menu:write", "menu", "Manage menu categories, items, variants"),
    ("orders:read", "orders", "View orders"),
    ("orders:write", "orders", "Create and update orders"),
    ("pos:operate", "pos", "Operate POS terminal"),
    ("kitchen:operate", "kitchen", "Operate Kitchen Display System"),
    ("waiter:operate", "waiter", "Operate Waiter service view"),
    ("billing:read", "billing", "View invoices and payments"),
    ("billing:write", "billing", "Generate invoices and process payments"),
    ("billing:refund", "billing", "Issue refunds and voids"),
    ("inventory:read", "inventory", "View inventory and recipes"),
    ("inventory:write", "inventory", "Manage stock, recipes, and purchasing"),
    ("crm:read", "crm", "View customers and loyalty"),
    ("crm:write", "crm", "Manage customers, coupons, and campaigns"),
    ("analytics:read", "analytics", "View analytics and reports"),
    ("settings:write", "settings", "Manage restaurant settings"),
]

DEFAULT_ROLE_PERMISSIONS = {
    "owner": [p[0] for p in DEFAULT_PERMISSIONS],
    "manager": [p[0] for p in DEFAULT_PERMISSIONS if p[0] != "settings:write"],
    "cashier": [
        "tables:read", "menu:read", "orders:read", "orders:write",
        "pos:operate", "billing:read", "billing:write", "crm:read",
    ],
    "kitchen": ["orders:read", "kitchen:operate", "menu:read"],
    "waiter": ["tables:read", "menu:read", "orders:read", "orders:write", "waiter:operate", "billing:read"],
}


def require_permission(permission_code: str) -> Callable[[TenantContext], TenantContext]:
    def _checker(ctx: TenantContext = Depends(require_tenant_context)) -> TenantContext:
        if not ctx.has_permission(permission_code):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission_code}",
            )
        return ctx

    return _checker

