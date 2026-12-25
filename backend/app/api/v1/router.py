"""API v1 router aggregation."""
from fastapi import APIRouter

from app.modules.analytics.router import router as analytics_router
from app.modules.authentication.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.branches.router import router as branches_router
from app.modules.customers.router import router as customers_router
from app.modules.inventory.router import router as inventory_router
from app.modules.kitchen.router import router as kitchen_router
from app.modules.menu.router import router as menu_router
from app.modules.orders.router import router as orders_router
from app.modules.payments.router import router as payments_router
from app.modules.tables.router import router as tables_router
from app.modules.tenants.admin_router import router as admin_router
from app.modules.users.router import router as users_router
from app.modules.waiters.router import router as waiters_router

api_v1_router = APIRouter()


@api_v1_router.get("/health", tags=["Health"])
async def api_health():
    return {"status": "ok", "service": "paakghar-api", "version": "1.0.0"}


api_v1_router.include_router(auth_router)
api_v1_router.include_router(branches_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(tables_router)
api_v1_router.include_router(menu_router)
api_v1_router.include_router(orders_router)
api_v1_router.include_router(kitchen_router)
api_v1_router.include_router(waiters_router)
api_v1_router.include_router(billing_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(inventory_router)
api_v1_router.include_router(customers_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(admin_router)
