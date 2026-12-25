"""Branch management API routes with subscription limit enforcement."""
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.branches.models import Branch
from app.modules.subscriptions.models import Subscription, SubscriptionPlan

router = APIRouter(prefix="/branches", tags=["Branches"])


class BranchCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=40)
    address: Optional[str] = None
    city: Optional[str] = "Guwahati"
    state: Optional[str] = "Assam"
    phone: Optional[str] = None
    gstin_override: Optional[str] = None


class BranchUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("")
async def list_branches(
    ctx: TenantContext = Depends(require_permission("branches:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Branch).where(Branch.tenant_id == ctx.tenant_id)
    if ctx.allowed_branch_ids is not None:
        q = q.where(Branch.id.in_(ctx.allowed_branch_ids))
    rows = (await db.execute(q.order_by(Branch.created_at))).scalars().all()
    return [
        {
            "id": str(b.id),
            "name": b.name,
            "code": b.code,
            "address": b.address,
            "city": b.city,
            "state": b.state,
            "phone": b.phone,
            "is_active": b.is_active,
        }
        for b in rows
    ]


@router.post("", status_code=201)
async def create_branch(
    payload: BranchCreate,
    ctx: TenantContext = Depends(require_permission("branches:write")),
    db: AsyncSession = Depends(get_db),
):
    # Enforce subscription plan branch limit
    sub_plan = (
        await db.execute(
            select(SubscriptionPlan)
            .join(Subscription, Subscription.plan_id == SubscriptionPlan.id)
            .where(Subscription.tenant_id == ctx.tenant_id)
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if sub_plan:
        current_count = (
            await db.execute(select(func.count(Branch.id)).where(Branch.tenant_id == ctx.tenant_id))
        ).scalar_one()
        if current_count >= sub_plan.max_branches:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Branch limit ({sub_plan.max_branches}) reached for {sub_plan.name} plan",
            )

    exists = (
        await db.execute(
            select(Branch).where(Branch.tenant_id == ctx.tenant_id, Branch.code == payload.code.upper())
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Branch code already exists")

    branch = Branch(
        tenant_id=ctx.tenant_id,
        name=payload.name,
        code=payload.code.upper(),
        address=payload.address,
        city=payload.city,
        state=payload.state,
        phone=payload.phone,
        gstin_override=payload.gstin_override,
    )
    db.add(branch)
    await db.commit()
    await db.refresh(branch)
    return {"id": str(branch.id), "name": branch.name, "code": branch.code, "city": branch.city}


@router.patch("/{branch_id}")
async def update_branch(
    branch_id: uuid.UUID,
    payload: BranchUpdate,
    ctx: TenantContext = Depends(require_permission("branches:write")),
    db: AsyncSession = Depends(get_db),
):
    branch = (
        await db.execute(
            select(Branch).where(Branch.id == branch_id, Branch.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not branch:
        raise HTTPException(status_code=404, detail="Branch not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(branch, k, v)
    await db.commit()
    return {"id": str(branch.id), "name": branch.name, "is_active": branch.is_active}

