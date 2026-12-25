"""CRM Customers, Loyalty Points, Coupons, and Marketing Campaigns."""
import uuid
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.customers.models import Campaign, Coupon, Customer, LoyaltyAccount, LoyaltyTransaction
from app.modules.orders.models import Order

router = APIRouter(tags=["CRM & Loyalty"])


class CustomerCreate(BaseModel):
    phone: str = Field(..., min_length=6, max_length=30)
    full_name: str = Field(..., min_length=2, max_length=150)
    email: Optional[str] = None
    consent_whatsapp: bool = True


class CouponCreate(BaseModel):
    code: str = Field(..., min_length=3, max_length=40)
    discount_type: str = Field(default="percentage", pattern="^(percentage|flat)$")
    value: Decimal = Field(..., gt=0)
    min_order_amount: Decimal = Field(default=Decimal("0.00"), ge=0)


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    channel: str = Field(default="whatsapp", pattern="^(whatsapp|sms|email)$")
    message_template: str = Field(..., min_length=5)
    target_segment: str = "all"


class LoyaltyRedeemRequest(BaseModel):
    points: int = Field(..., gt=0)
    reason: str = Field(default="POS loyalty redemption", max_length=150)
    invoice_id: Optional[uuid.UUID] = None


@router.get("/customers")
async def list_customers(
    ctx: TenantContext = Depends(require_permission("crm:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Customer).where(Customer.tenant_id == ctx.tenant_id).order_by(Customer.lifetime_value.desc())
        )
    ).scalars().all()
    res = []
    for c in rows:
        la = (
            await db.execute(select(LoyaltyAccount).where(LoyaltyAccount.customer_id == c.id))
        ).scalar_one_or_none()
        res.append(
            {
                "id": str(c.id),
                "full_name": c.full_name,
                "phone": c.phone,
                "email": c.email,
                "total_orders": c.total_orders,
                "lifetime_value": float(c.lifetime_value),
                "loyalty_points": la.points_balance if la else 0,
                "opt_out": c.opt_out,
            }
        )
    return res


@router.post("/customers", status_code=201)
async def create_customer(
    payload: CustomerCreate,
    ctx: TenantContext = Depends(require_permission("crm:write")),
    db: AsyncSession = Depends(get_db),
):
    exists = (
        await db.execute(
            select(Customer).where(Customer.tenant_id == ctx.tenant_id, Customer.phone == payload.phone)
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Customer with this phone already exists")
    c = Customer(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(c)
    await db.flush()
    db.add(LoyaltyAccount(tenant_id=ctx.tenant_id, customer_id=c.id, points_balance=0))
    await db.commit()
    return {"id": str(c.id), "full_name": c.full_name, "phone": c.phone}


@router.get("/customers/{customer_id}/orders")
async def customer_orders(
    customer_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("crm:read")),
    db: AsyncSession = Depends(get_db),
):
    orders = (
        await db.execute(
            select(Order).where(Order.tenant_id == ctx.tenant_id, Order.customer_id == customer_id)
        )
    ).scalars().all()
    return [
        {"id": str(o.id), "order_number": o.order_number, "total_amount": float(o.total_amount), "status": o.status}
        for o in orders
    ]


@router.get("/coupons")
async def list_coupons(
    ctx: TenantContext = Depends(require_permission("crm:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Coupon).where(Coupon.tenant_id == ctx.tenant_id))).scalars().all()
    return [
        {
            "id": str(c.id),
            "code": c.code,
            "discount_type": c.discount_type,
            "value": float(c.value),
            "is_active": c.is_active,
        }
        for c in rows
    ]


@router.post("/coupons", status_code=201)
async def create_coupon(
    payload: CouponCreate,
    ctx: TenantContext = Depends(require_permission("crm:write")),
    db: AsyncSession = Depends(get_db),
):
    c = Coupon(
        tenant_id=ctx.tenant_id,
        code=payload.code.upper(),
        discount_type=payload.discount_type,
        value=payload.value,
        min_order_amount=payload.min_order_amount,
    )
    db.add(c)
    await db.commit()
    return {"id": str(c.id), "code": c.code}


@router.post("/campaigns", status_code=201)
async def create_campaign(
    payload: CampaignCreate,
    ctx: TenantContext = Depends(require_permission("crm:write")),
    db: AsyncSession = Depends(get_db),
):
    eligible_count = len(
        (
            await db.execute(
                select(Customer).where(
                    Customer.tenant_id == ctx.tenant_id,
                    Customer.opt_out.is_(False),
                )
            )
        ).scalars().all()
    )
    camp = Campaign(tenant_id=ctx.tenant_id, **payload.model_dump(), status="ready", sent_count=eligible_count)
    db.add(camp)
    await db.commit()
    return {"id": str(camp.id), "name": camp.name, "eligible_recipients": eligible_count}


@router.post("/customers/{customer_id}/loyalty/redeem")
async def redeem_loyalty_points(
    customer_id: uuid.UUID,
    payload: LoyaltyRedeemRequest,
    ctx: TenantContext = Depends(require_permission("crm:write")),
    db: AsyncSession = Depends(get_db),
):
    la = (
        await db.execute(
            select(LoyaltyAccount).where(
                LoyaltyAccount.customer_id == customer_id,
                LoyaltyAccount.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if not la:
        raise HTTPException(status_code=404, detail="Loyalty account not found")
    if la.points_balance < payload.points:
        raise HTTPException(status_code=400, detail="Insufficient loyalty points")

    la.points_balance -= payload.points
    db.add(
        LoyaltyTransaction(
            tenant_id=ctx.tenant_id,
            loyalty_account_id=la.id,
            points_delta=-payload.points,
            reason=payload.reason,
            reference_id=str(payload.invoice_id) if payload.invoice_id else None,
        )
    )
    await db.commit()
    return {"customer_id": str(customer_id), "points_redeemed": payload.points, "points_balance": la.points_balance}

