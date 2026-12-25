"""Jajabor AI Super Admin Panel APIs: Tenants, Plans, Support Tickets, Health."""
import uuid
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.tenant_context import TenantContext, require_super_admin
from app.modules.audit.models import SupportTicket
from app.modules.branches.models import Branch
from app.modules.subscriptions.models import Subscription, SubscriptionPlan
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

router = APIRouter(prefix="/admin", tags=["Super Admin (Jajabor AI)"])


class TenantStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(pending|trial|active|suspended)$")


class PlanUpdate(BaseModel):
    price_monthly: Optional[Decimal] = None
    price_yearly: Optional[Decimal] = None
    max_branches: Optional[int] = None
    max_users: Optional[int] = None
    max_storage_mb: Optional[int] = None


@router.get("/overview")
async def saas_overview(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    total_tenants = (await db.execute(select(func.count(Tenant.id)))).scalar_one()
    active_tenants = (
        await db.execute(select(func.count(Tenant.id)).where(Tenant.status == "active"))
    ).scalar_one()
    trial_tenants = (
        await db.execute(select(func.count(Tenant.id)).where(Tenant.status == "trial"))
    ).scalar_one()
    total_branches = (await db.execute(select(func.count(Branch.id)))).scalar_one()
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one()
    open_tickets = (
        await db.execute(select(func.count(SupportTicket.id)).where(SupportTicket.status == "open"))
    ).scalar_one()

    return {
        "total_tenants": total_tenants,
        "active_tenants": active_tenants,
        "trial_tenants": trial_tenants,
        "total_branches": total_branches,
        "total_users": total_users,
        "open_support_tickets": open_tickets,
        "system_health": "healthy",
    }


@router.get("/tenants")
async def list_tenants(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    tenants = (await db.execute(select(Tenant).order_by(Tenant.created_at.desc()))).scalars().all()
    res = []
    for t in tenants:
        branch_count = (
            await db.execute(select(func.count(Branch.id)).where(Branch.tenant_id == t.id))
        ).scalar_one()
        sub = (
            await db.execute(
                select(Subscription, SubscriptionPlan)
                .join(SubscriptionPlan, SubscriptionPlan.id == Subscription.plan_id)
                .where(Subscription.tenant_id == t.id)
                .limit(1)
            )
        ).first()
        res.append(
            {
                "id": str(t.id),
                "name": t.name,
                "slug": t.slug,
                "brand_name_assamese": t.brand_name_assamese,
                "status": t.status,
                "branch_count": branch_count,
                "plan": sub[1].name if sub else None,
                "created_at": t.created_at.isoformat(),
            }
        )
    return res


@router.patch("/tenants/{tenant_id}/status")
async def update_tenant_status(
    tenant_id: uuid.UUID,
    payload: TenantStatusUpdate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    tenant.status = payload.status
    await db.commit()
    return {"id": str(tenant.id), "status": tenant.status}


@router.get("/plans")
async def list_plans(db: AsyncSession = Depends(get_db)):
    plans = (await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.price_monthly))).scalars().all()
    return [
        {
            "id": str(p.id),
            "code": p.code,
            "name": p.name,
            "price_monthly": float(p.price_monthly),
            "price_yearly": float(p.price_yearly),
            "max_branches": p.max_branches,
            "max_users": p.max_users,
            "trial_days": p.trial_days,
            "features": p.features_json,
        }
        for p in plans
    ]


@router.patch("/plans/{plan_id}")
async def update_plan(
    plan_id: uuid.UUID,
    payload: PlanUpdate,
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == plan_id))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(plan, k, v)
    await db.commit()
    return {"id": str(plan.id), "code": plan.code, "price_monthly": float(plan.price_monthly)}


@router.get("/support-tickets")
async def list_support_tickets(
    ctx: TenantContext = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(SupportTicket).order_by(SupportTicket.created_at.desc()))).scalars().all()
    return [
        {
            "id": str(s.id),
            "tenant_id": str(s.tenant_id),
            "subject": s.subject,
            "priority": s.priority,
            "status": s.status,
            "created_at": s.created_at.isoformat(),
        }
        for s in rows
    ]

