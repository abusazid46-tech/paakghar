"""Authentication and restaurant onboarding API routes."""
from typing import Optional
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.tenant_context import TenantContext, get_current_context
from app.modules.authentication import service
from app.modules.branches.models import Branch

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRestaurantRequest(BaseModel):
    restaurant_name: str = Field(..., min_length=2, max_length=150)
    brand_name_assamese: Optional[str] = Field(None, max_length=150)
    owner_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=30)
    password: str = Field(..., min_length=8, max_length=128)
    branch_name: str = Field(default="Main Branch", max_length=150)
    city: Optional[str] = Field(default="Guwahati", max_length=80)
    state: Optional[str] = Field(default="Assam", max_length=80)
    plan_code: str = Field(default="PROFESSIONAL")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16)
    new_password: str = Field(..., min_length=8, max_length=128)


@router.post("/register-restaurant", status_code=201)
@limiter.limit("10/minute")
async def register_restaurant(
    request: Request, payload: RegisterRestaurantRequest, db: AsyncSession = Depends(get_db)
):
    return await service.register_restaurant(db, **payload.model_dump())


@router.post("/login")
@limiter.limit("20/minute")
async def login(request: Request, payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    return await service.login_user(db, email=payload.email, password=payload.password)


@router.post("/forgot-password")
@limiter.limit("10/minute")
async def forgot_password(
    request: Request, payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)
):
    return await service.request_password_reset(db, email=payload.email)


@router.post("/reset-password")
@limiter.limit("10/minute")
async def reset_password(
    request: Request, payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
):
    return await service.reset_password(db, token=payload.token, new_password=payload.new_password)


@router.post("/refresh")
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    return await service.refresh_access_token(db, refresh_token=payload.refresh_token)


@router.post("/logout")
async def logout(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    await service.logout_user(db, refresh_token=payload.refresh_token)
    return {"status": "logged_out"}


@router.get("/me")
async def me(ctx: TenantContext = Depends(get_current_context), db: AsyncSession = Depends(get_db)):
    branches = []
    if ctx.tenant_id:
        q = select(Branch).where(Branch.tenant_id == ctx.tenant_id, Branch.is_active.is_(True))
        if ctx.allowed_branch_ids is not None:
            q = q.where(Branch.id.in_(ctx.allowed_branch_ids))
        branches = [
            {"id": str(b.id), "name": b.name, "code": b.code, "city": b.city}
            for b in (await db.execute(q)).scalars().all()
        ]
    return {
        "user": {
            "id": str(ctx.user.id),
            "email": ctx.user.email,
            "full_name": ctx.user.full_name,
            "is_super_admin": ctx.is_super_admin,
        },
        "tenant": (
            {
                "id": str(ctx.tenant.id),
                "name": ctx.tenant.name,
                "slug": ctx.tenant.slug,
                "brand_name_assamese": ctx.tenant.brand_name_assamese,
                "primary_color": ctx.tenant.primary_color,
                "status": ctx.tenant.status,
            }
            if ctx.tenant
            else None
        ),
        "roles": sorted(ctx.roles),
        "permissions": sorted(ctx.permissions),
        "branches": branches,
    }

