"""GST Billing, Tax Rules, and Consolidated Table Invoicing."""
import secrets
import uuid
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, utcnow
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.billing.models import Invoice, InvoiceItem, TaxRule
from app.modules.orders.models import Order, OrderItem
from app.modules.tables.models import TableSession

router = APIRouter(tags=["Billing & Invoices"])


class TaxRuleCreate(BaseModel):
    branch_id: Optional[uuid.UUID] = None
    name: str = Field(..., min_length=2, max_length=80)
    cgst_rate: Decimal = Field(default=Decimal("2.50"), ge=0, le=14)
    sgst_rate: Decimal = Field(default=Decimal("2.50"), ge=0, le=14)
    igst_rate: Decimal = Field(default=Decimal("0.00"), ge=0, le=28)
    service_charge_rate: Decimal = Field(default=Decimal("0.00"), ge=0, le=15)
    is_default: bool = True


class InvoiceCreate(BaseModel):
    table_session_id: Optional[uuid.UUID] = None
    order_id: Optional[uuid.UUID] = None
    discount_total: Decimal = Field(default=Decimal("0.00"), ge=0)
    gstin_customer: Optional[str] = None


@router.get("/billing/tax-rules")
async def list_tax_rules(
    ctx: TenantContext = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(select(TaxRule).where(TaxRule.tenant_id == ctx.tenant_id))
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "cgst_rate": float(r.cgst_rate),
            "sgst_rate": float(r.sgst_rate),
            "igst_rate": float(r.igst_rate),
            "service_charge_rate": float(r.service_charge_rate),
            "is_default": r.is_default,
        }
        for r in rows
    ]


@router.post("/billing/tax-rules", status_code=201)
async def create_tax_rule(
    payload: TaxRuleCreate,
    ctx: TenantContext = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    rule = TaxRule(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(rule)
    await db.commit()
    return {"id": str(rule.id), "name": rule.name}


@router.post("/invoices", status_code=201)
async def generate_invoice(
    payload: InvoiceCreate,
    ctx: TenantContext = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    if not payload.table_session_id and not payload.order_id:
        raise HTTPException(status_code=400, detail="Provide table_session_id or order_id")

    orders = []
    branch_id = None
    customer_id = None
    if payload.table_session_id:
        session = (
            await db.execute(
                select(TableSession).where(
                    TableSession.id == payload.table_session_id,
                    TableSession.tenant_id == ctx.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="Table session not found")
        branch_id = session.branch_id
        orders = (
            await db.execute(
                select(Order).where(
                    Order.table_session_id == session.id,
                    Order.status != "CANCELLED",
                    Order.is_held.is_(False),
                )
            )
        ).scalars().all()
    else:
        order = (
            await db.execute(
                select(Order).where(Order.id == payload.order_id, Order.tenant_id == ctx.tenant_id)
            )
        ).scalar_one_or_none()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        branch_id = order.branch_id
        customer_id = order.customer_id
        orders = [order]

    if not orders:
        raise HTTPException(status_code=400, detail="No billable orders found")

    ctx.check_branch_access(branch_id)
    if not customer_id:
        customer_id = next((o.customer_id for o in orders if o.customer_id), None)

    tax_rule = (
        await db.execute(
            select(TaxRule).where(TaxRule.tenant_id == ctx.tenant_id, TaxRule.is_default.is_(True)).limit(1)
        )
    ).scalar_one_or_none()
    cgst_rate = tax_rule.cgst_rate if tax_rule else Decimal("2.50")
    sgst_rate = tax_rule.sgst_rate if tax_rule else Decimal("2.50")
    sc_rate = tax_rule.service_charge_rate if tax_rule else Decimal("0.00")

    subtotal = sum((Decimal(o.subtotal) for o in orders), Decimal("0.00"))
    discount_total = min(
        payload.discount_total + sum((Decimal(o.discount_amount) for o in orders), Decimal("0.00")),
        subtotal,
    )
    taxable = subtotal - discount_total
    cgst_total = (taxable * cgst_rate / Decimal("100")).quantize(Decimal("0.01"))
    sgst_total = (taxable * sgst_rate / Decimal("100")).quantize(Decimal("0.01"))
    service_charge_total = (taxable * sc_rate / Decimal("100")).quantize(Decimal("0.01"))
    grand_total = (taxable + cgst_total + sgst_total + service_charge_total).quantize(Decimal("0.01"))

    inv = Invoice(
        tenant_id=ctx.tenant_id,
        branch_id=branch_id,
        table_session_id=payload.table_session_id,
        order_id=payload.order_id,
        customer_id=customer_id,
        invoice_number=f"INV-{secrets.token_hex(4).upper()}",
        subtotal=subtotal,
        discount_total=discount_total,
        cgst_total=cgst_total,
        sgst_total=sgst_total,
        service_charge_total=service_charge_total,
        grand_total=grand_total,
        paid_total=Decimal("0.00"),
        balance_due=grand_total,
        status="issued",
        gstin_restaurant=ctx.tenant.gstin if ctx.tenant else None,
        gstin_customer=payload.gstin_customer,
        finalized_at=utcnow(),
    )
    db.add(inv)
    await db.flush()

    for o in orders:
        items = (await db.execute(select(OrderItem).where(OrderItem.order_id == o.id))).scalars().all()
        for it in items:
            if it.status == "CANCELLED":
                continue
            desc = (
                f"{it.item_name_snapshot} ({it.variant_name_snapshot})"
                if it.variant_name_snapshot
                else it.item_name_snapshot
            )
            db.add(
                InvoiceItem(
                    tenant_id=ctx.tenant_id,
                    invoice_id=inv.id,
                    description=desc,
                    quantity=it.quantity,
                    unit_price=it.unit_price_snapshot,
                    tax_rate=cgst_rate + sgst_rate,
                    line_total=it.line_total,
                )
            )

    await db.commit()
    return {
        "id": str(inv.id),
        "invoice_number": inv.invoice_number,
        "subtotal": float(inv.subtotal),
        "discount_total": float(inv.discount_total),
        "cgst_total": float(inv.cgst_total),
        "sgst_total": float(inv.sgst_total),
        "service_charge_total": float(inv.service_charge_total),
        "grand_total": float(inv.grand_total),
        "paid_total": float(inv.paid_total),
        "balance_due": float(inv.balance_due),
        "status": inv.status,
    }


@router.get("/invoices")
async def list_invoices(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Invoice).where(Invoice.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(Invoice.branch_id == branch_id)
    rows = (await db.execute(q.order_by(Invoice.created_at.desc()).limit(100))).scalars().all()
    return [
        {
            "id": str(i.id),
            "invoice_number": i.invoice_number,
            "grand_total": float(i.grand_total),
            "paid_total": float(i.paid_total),
            "balance_due": float(i.balance_due),
            "status": i.status,
            "created_at": i.created_at.isoformat(),
        }
        for i in rows
    ]


@router.get("/invoices/{invoice_id}")
async def get_invoice(
    invoice_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("billing:read")),
    db: AsyncSession = Depends(get_db),
):
    inv = (
        await db.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    items = (await db.execute(select(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))).scalars().all()
    return {
        "id": str(inv.id),
        "invoice_number": inv.invoice_number,
        "subtotal": float(inv.subtotal),
        "discount_total": float(inv.discount_total),
        "cgst_total": float(inv.cgst_total),
        "sgst_total": float(inv.sgst_total),
        "service_charge_total": float(inv.service_charge_total),
        "grand_total": float(inv.grand_total),
        "paid_total": float(inv.paid_total),
        "balance_due": float(inv.balance_due),
        "status": inv.status,
        "gstin_restaurant": inv.gstin_restaurant,
        "items": [
            {
                "description": it.description,
                "quantity": it.quantity,
                "unit_price": float(it.unit_price),
                "line_total": float(it.line_total),
            }
            for it in items
        ],
    }

