"""Analytics, Reporting, CSV Export, and Explainable AI Recommendations."""
import csv
import io
import uuid
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.billing.models import Invoice
from app.modules.inventory.models import Ingredient, StockMovement
from app.modules.orders.models import Order, OrderItem
from app.modules.payments.models import Payment, Refund
from app.modules.tables.models import DiningTable

router = APIRouter(tags=["Analytics & AI"])


@router.get("/analytics/overview")
async def analytics_overview(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    ord_q = select(Order).where(Order.tenant_id == ctx.tenant_id, Order.is_held.is_(False))
    tbl_q = select(DiningTable).where(DiningTable.tenant_id == ctx.tenant_id)
    ing_q = select(Ingredient).where(Ingredient.tenant_id == ctx.tenant_id)
    pay_q = select(Payment).where(Payment.tenant_id == ctx.tenant_id, Payment.status == "SUCCESS")

    if branch_id:
        ctx.check_branch_access(branch_id)
        ord_q = ord_q.where(Order.branch_id == branch_id)
        tbl_q = tbl_q.where(DiningTable.branch_id == branch_id)
        ing_q = ing_q.where(Ingredient.branch_id == branch_id)
        pay_q = pay_q.where(Payment.branch_id == branch_id)

    orders = (await db.execute(ord_q)).scalars().all()
    held_q = select(Order).where(Order.tenant_id == ctx.tenant_id, Order.is_held.is_(True))
    if branch_id:
        held_q = held_q.where(Order.branch_id == branch_id)
    held_orders_count = len((await db.execute(held_q)).scalars().all())

    tables = (await db.execute(tbl_q)).scalars().all()
    ingredients = (await db.execute(ing_q)).scalars().all()
    payments = (await db.execute(pay_q)).scalars().all()

    non_cancelled = [o for o in orders if o.status != "CANCELLED"]
    total_revenue = sum((Decimal(o.total_amount) for o in non_cancelled), Decimal("0.00"))
    collected_revenue = sum((Decimal(p.amount) for p in payments), Decimal("0.00"))
    total_orders = len(non_cancelled)
    avg_order_value = (total_revenue / total_orders).quantize(Decimal("0.01")) if total_orders else Decimal("0.00")

    pending_kitchen = sum(1 for o in orders if o.status in ("NEW", "ACCEPTED", "PREPARING"))
    completed_orders = sum(1 for o in orders if o.status == "SERVED")
    cancelled_orders = sum(1 for o in orders if o.status == "CANCELLED")
    occupied_tables = sum(1 for t in tables if t.status in ("occupied", "bill_requested"))
    low_stock_items = [
        {"id": str(i.id), "name": i.name, "current_stock": float(i.current_stock), "unit": i.unit}
        for i in ingredients
        if i.current_stock <= i.reorder_level
    ]

    payment_breakdown: dict[str, float] = {}
    for p in payments:
        payment_breakdown[p.method] = round(payment_breakdown.get(p.method, 0.0) + float(p.amount), 2)

    top_dishes_rows = (
        await db.execute(
            select(
                OrderItem.item_name_snapshot,
                func.sum(OrderItem.quantity).label("qty"),
                func.sum(OrderItem.line_total).label("rev"),
            )
            .where(OrderItem.tenant_id == ctx.tenant_id, OrderItem.status != "CANCELLED")
            .group_by(OrderItem.item_name_snapshot)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(5)
        )
    ).all()

    return {
        "total_revenue": float(total_revenue),
        "collected_revenue": float(collected_revenue),
        "total_orders": total_orders,
        "held_orders": held_orders_count,
        "average_order_value": float(avg_order_value),
        "total_tables": len(tables),
        "occupied_tables": occupied_tables,
        "pending_kitchen_orders": pending_kitchen,
        "completed_orders": completed_orders,
        "cancelled_orders": cancelled_orders,
        "low_stock_count": len(low_stock_items),
        "low_stock_alerts": low_stock_items,
        "payment_breakdown": payment_breakdown,
        "top_selling_dishes": [
            {"name": r[0], "quantity": int(r[1]), "revenue": float(r[2])} for r in top_dishes_rows
        ],
    }


@router.get("/analytics/sales")
async def sales_report(
    ctx: TenantContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    invoices = (
        await db.execute(select(Invoice).where(Invoice.tenant_id == ctx.tenant_id, Invoice.status != "void"))
    ).scalars().all()
    refunds = (await db.execute(select(Refund).where(Refund.tenant_id == ctx.tenant_id))).scalars().all()
    consumptions = (
        await db.execute(
            select(StockMovement).where(
                StockMovement.tenant_id == ctx.tenant_id,
                StockMovement.movement_type == "consumption",
            )
        )
    ).scalars().all()

    gross_sales = sum((Decimal(i.subtotal) for i in invoices), Decimal("0.00"))
    discounts = sum((Decimal(i.discount_total) for i in invoices), Decimal("0.00"))
    net_sales = gross_sales - discounts
    tax_collected = sum((Decimal(i.cgst_total) + Decimal(i.sgst_total) for i in invoices), Decimal("0.00"))
    actual_payments = sum((Decimal(i.paid_total) for i in invoices), Decimal("0.00"))
    refunds_total = sum((Decimal(r.amount) for r in refunds), Decimal("0.00"))
    ingredient_cost = sum(
        (abs(Decimal(m.quantity_delta)) * Decimal(m.unit_cost) for m in consumptions), Decimal("0.00")
    ).quantize(Decimal("0.01"))

    return {
        "gross_sales": float(gross_sales),
        "discounts": float(discounts),
        "net_sales": float(net_sales),
        "tax_collected": float(tax_collected),
        "refunds": float(refunds_total),
        "actual_payments_received": float(actual_payments),
        "ingredient_cost": float(ingredient_cost),
        "gross_margin_before_operating_expenses": float(net_sales - ingredient_cost),
        "note": "Gross margin excludes rent, payroll, utilities, and other operating expenses.",
    }


@router.get("/analytics/sales/export")
async def export_sales_csv(
    ctx: TenantContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    invoices = (
        await db.execute(select(Invoice).where(Invoice.tenant_id == ctx.tenant_id).order_by(Invoice.created_at.desc()))
    ).scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Invoice Number", "Subtotal", "Discount", "CGST", "SGST", "Grand Total", "Paid", "Status", "Date"])
    for i in invoices:
        writer.writerow([
            i.invoice_number,
            float(i.subtotal),
            float(i.discount_total),
            float(i.cgst_total),
            float(i.sgst_total),
            float(i.grand_total),
            float(i.paid_total),
            i.status,
            i.created_at.isoformat(),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=paakghar_sales_report.csv"},
    )


@router.get("/ai/recommendations")
async def ai_recommendations(
    ctx: TenantContext = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
):
    """Explainable, read-only AI recommendations derived from real historical data."""
    ingredients = (
        await db.execute(select(Ingredient).where(Ingredient.tenant_id == ctx.tenant_id))
    ).scalars().all()
    low_stock = [i for i in ingredients if i.current_stock <= i.reorder_level]

    top_items = (
        await db.execute(
            select(OrderItem.item_name_snapshot, func.sum(OrderItem.quantity).label("qty"))
            .where(OrderItem.tenant_id == ctx.tenant_id, OrderItem.status != "CANCELLED")
            .group_by(OrderItem.item_name_snapshot)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(3)
        )
    ).all()

    recommendations = []
    for ing in low_stock[:5]:
        recommendations.append(
            {
                "type": "low_stock_prediction",
                "title": f"Reorder {ing.name} soon",
                "explanation": f"Current stock ({float(ing.current_stock)} {ing.unit}) is at or below reorder threshold ({float(ing.reorder_level)} {ing.unit}).",
                "suggested_action": f"Create Purchase Order for {float(ing.reorder_level * 2)} {ing.unit}.",
                "requires_human_approval": True,
            }
        )
    if top_items:
        star_names = ", ".join(r[0] for r in top_items)
        recommendations.append(
            {
                "type": "menu_profitability",
                "title": "Highlight top-performing dishes",
                "explanation": f"Based on order volume, {star_names} are your highest-demand items.",
                "suggested_action": "Feature these dishes in your QR menu header or WhatsApp weekend promo.",
                "requires_human_approval": True,
            }
        )
    return {"recommendations": recommendations, "model": "paakghar-explainable-heuristics-v1"}

