"""Staff user and role management API routes."""
import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.security import hash_password
from app.core.tenant_context import TenantContext
from app.modules.branches.models import Branch
from app.modules.roles.models import Role, UserBranchAccess, UserRole
from app.modules.subscriptions.models import Subscription, SubscriptionPlan
from app.modules.users.models import User

router = APIRouter(tags=["Users & Roles"])


class StaffCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=128)
    role_code: str = Field(default="waiter")
    branch_ids: List[uuid.UUID] = Field(default_factory=list)


@router.get("/users")
async def list_users(
    ctx: TenantContext = Depends(require_permission("users:read")),
    db: AsyncSession = Depends(get_db),
):
    users = (
        await db.execute(select(User).where(User.tenant_id == ctx.tenant_id).order_by(User.created_at))
    ).scalars().all()
    result = []
    for u in users:
        roles = list(
            (
                await db.execute(
                    select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == u.id)
                )
            ).scalars().all()
        )
        branches = [
            str(bid)
            for bid in (
                await db.execute(select(UserBranchAccess.branch_id).where(UserBranchAccess.user_id == u.id))
            ).scalars().all()
        ]
        result.append(
            {
                "id": str(u.id),
                "full_name": u.full_name,
                "email": u.email,
                "phone": u.phone,
                "is_active": u.is_active,
                "roles": roles,
                "branch_ids": branches,
            }
        )
    return result


@router.post("/users", status_code=201)
async def create_user(
    payload: StaffCreate,
    ctx: TenantContext = Depends(require_permission("users:write")),
    db: AsyncSession = Depends(get_db),
):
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
            await db.execute(select(func.count(User.id)).where(User.tenant_id == ctx.tenant_id))
        ).scalar_one()
        if current_count >= sub_plan.max_users:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"User limit ({sub_plan.max_users}) reached for {sub_plan.name} plan",
            )

    if (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already exists")

    role = (
        await db.execute(
            select(Role).where(
                Role.code == payload.role_code,
                (Role.tenant_id == ctx.tenant_id) | (Role.tenant_id.is_(None)),
            )
        )
    ).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail=f"Role '{payload.role_code}' not found")

    user = User(
        tenant_id=ctx.tenant_id,
        email=payload.email,
        phone=payload.phone,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        is_super_admin=False,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    db.add(UserRole(tenant_id=ctx.tenant_id, user_id=user.id, role_id=role.id))

    for bid in payload.branch_ids:
        branch = (
            await db.execute(select(Branch).where(Branch.id == bid, Branch.tenant_id == ctx.tenant_id))
        ).scalar_one_or_none()
        if not branch:
            raise HTTPException(status_code=404, detail=f"Branch {bid} not found in tenant")
        db.add(UserBranchAccess(tenant_id=ctx.tenant_id, user_id=user.id, branch_id=bid))

    await db.commit()
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "roles": [role.code],
        "branch_ids": [str(b) for b in payload.branch_ids],
    }


@router.get("/roles")
async def list_roles(
    ctx: TenantContext = Depends(require_permission("users:read")),
    db: AsyncSession = Depends(get_db),
):
    roles = (
        await db.execute(
            select(Role).where((Role.tenant_id == ctx.tenant_id) | (Role.tenant_id.is_(None)))
        )
    ).scalars().all()
    return [{"id": str(r.id), "code": r.code, "name": r.name, "is_system": r.is_system} for r in roles]

