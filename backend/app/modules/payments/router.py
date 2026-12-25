"""Financial Payment Engine: Split/Partial Payments, Webhooks, Refunds, Settlement."""
import base64
import io
import json
import secrets
import uuid
from decimal import Decimal
from typing import Optional

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db, utcnow
from app.core.events import ws_manager
from app.core.permissions import require_permission
from app.core.security import verify_hmac_signature
from app.core.tenant_context import TenantContext
from app.modules.audit.models import AuditLog
from app.modules.billing.models import Invoice, InvoiceItem, TaxRule
from app.modules.customers.models import Customer, LoyaltyAccount, LoyaltyTransaction
from app.modules.inventory.models import Ingredient, Recipe, RecipeIngredient, StockMovement
from app.modules.orders.models import Order, OrderItem
from app.modules.payments.models import Payment, PaymentAllocation, PaymentWebhookEvent, Refund
from app.modules.tables.models import DiningTable, TableSession
from app.modules.tenants.models import Tenant

router = APIRouter(prefix="/payments", tags=["Payments"])


class PaymentCreate(BaseModel):
    invoice_id: uuid.UUID
    method: str = Field(..., pattern="^(upi|cash|card|razorpay|cashfree|other)$")
    amount: Decimal = Field(..., gt=0)
    reference_number: Optional[str] = None


class RefundCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=3, max_length=300)


async def _deduct_inventory_for_invoice(db: AsyncSession, inv: Invoice, user_id: Optional[uuid.UUID]) -> None:
    """Deduct recipe ingredients for all orders linked to this invoice."""
    if inv.table_session_id:
        orders = (
            await db.execute(
                select(Order).where(
                    Order.table_session_id == inv.table_session_id,
                    Order.status != "CANCELLED",
                )
            )
        ).scalars().all()
    elif inv.order_id:
        orders = (await db.execute(select(Order).where(Order.id == inv.order_id))).scalars().all()
    else:
        orders = []

    for o in orders:
        items = (await db.execute(select(OrderItem).where(OrderItem.order_id == o.id))).scalars().all()
        for oi in items:
            if oi.status == "CANCELLED":
                continue
            recipe = (
                await db.execute(
                    select(Recipe).where(
                        Recipe.tenant_id == inv.tenant_id,
                        Recipe.menu_item_id == oi.menu_item_id,
                    ).limit(1)
                )
            ).scalar_one_or_none()
            if not recipe:
                continue
            r_ings = (
                await db.execute(select(RecipeIngredient).where(RecipeIngredient.recipe_id == recipe.id))
            ).scalars().all()
            for ri in r_ings:
                ing = (
                    await db.execute(select(Ingredient).where(Ingredient.id == ri.ingredient_id))
                ).scalar_one_or_none()
                if not ing:
                    continue
                delta = -(Decimal(ri.quantity_required) * oi.quantity)
                ing.current_stock = Decimal(ing.current_stock) + delta
                db.add(
                    StockMovement(
                        tenant_id=inv.tenant_id,
                        branch_id=inv.branch_id,
                        ingredient_id=ing.id,
                        movement_type="consumption",
                        quantity_delta=delta,
                        unit_cost=ing.cost_per_unit,
                        reference_type="invoice",
                        reference_id=str(inv.id),
                        notes=f"Auto-deducted for {oi.item_name_snapshot} x{oi.quantity}",
                        created_by_user_id=user_id,
                    )
                )


async def _settle_invoice_if_paid(db: AsyncSession, inv: Invoice, user_id: Optional[uuid.UUID]) -> bool:
    """Finalize invoice, close table session, free table, deduct inventory, update CRM."""
    if inv.balance_due > Decimal("0.00"):
        inv.status = "partially_paid"
        return False

    inv.status = "paid"
    inv.balance_due = Decimal("0.00")

    if inv.table_session_id:
        ts = (await db.execute(select(TableSession).where(TableSession.id == inv.table_session_id))).scalar_one_or_none()
        if ts and ts.status != "closed":
            ts.status = "closed"
            ts.closed_at = utcnow()
            table = (await db.execute(select(DiningTable).where(DiningTable.id == ts.table_id))).scalar_one_or_none()
            if table:
                table.status = "available"
                await ws_manager.broadcast_event(
                    tenant_id=str(inv.tenant_id),
                    branch_id=str(inv.branch_id),
                    entity_id=str(table.id),
                    event_type="table.available",
                    payload={"table_id": str(table.id), "table_number": table.table_number},
                )

    await _deduct_inventory_for_invoice(db, inv, user_id)

    if inv.customer_id:
        cust = (await db.execute(select(Customer).where(Customer.id == inv.customer_id))).scalar_one_or_none()
        if cust:
            cust.total_orders += 1
            cust.lifetime_value = Decimal(cust.lifetime_value) + Decimal(inv.grand_total)
            points_earned = int(Decimal(inv.grand_total) // Decimal("100")) * 10
            if points_earned > 0:
                la = (
                    await db.execute(select(LoyaltyAccount).where(LoyaltyAccount.customer_id == cust.id))
                ).scalar_one_or_none()
                if not la:
                    la = LoyaltyAccount(tenant_id=inv.tenant_id, customer_id=cust.id, points_balance=0)
                    db.add(la)
                    await db.flush()
                la.points_balance += points_earned
                db.add(
                    LoyaltyTransaction(
                        tenant_id=inv.tenant_id,
                        loyalty_account_id=la.id,
                        points_delta=points_earned,
                        reason=f"Earned on invoice {inv.invoice_number}",
                        reference_id=str(inv.id),
                    )
                )
    return True


@router.post("/create", status_code=201)
async def create_payment(
    payload: PaymentCreate,
    ctx: TenantContext = Depends(require_permission("billing:write")),
    db: AsyncSession = Depends(get_db),
):
    inv = (
        await db.execute(
            select(Invoice).where(Invoice.id == payload.invoice_id, Invoice.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if inv.status == "paid":
        raise HTTPException(status_code=400, detail="Invoice is already fully paid")
    if payload.amount > inv.balance_due:
        raise HTTPException(status_code=400, detail="Payment amount exceeds balance due")

    is_gateway = payload.method in ("razorpay", "cashfree")
    payment = Payment(
        tenant_id=ctx.tenant_id,
        branch_id=inv.branch_id,
        invoice_id=inv.id,
        table_session_id=inv.table_session_id,
        method=payload.method,
        amount=payload.amount,
        status="INITIATED" if is_gateway else "SUCCESS",
        gateway_order_id=f"gw_ord_{secrets.token_hex(6)}" if is_gateway else None,
        reference_number=payload.reference_number,
        paid_at=None if is_gateway else utcnow(),
    )
    db.add(payment)
    await db.flush()

    settled = False
    if not is_gateway:
        db.add(
            PaymentAllocation(
                tenant_id=ctx.tenant_id,
                payment_id=payment.id,
                invoice_id=inv.id,
                amount=payload.amount,
            )
        )
        inv.paid_total = (Decimal(inv.paid_total) + payload.amount).quantize(Decimal("0.01"))
        inv.balance_due = (Decimal(inv.grand_total) - Decimal(inv.paid_total)).quantize(Decimal("0.01"))
        settled = await _settle_invoice_if_paid(db, inv, ctx.user.id)

    db.add(
        AuditLog(
            tenant_id=ctx.tenant_id,
            user_id=ctx.user.id,
            action="payment.created",
            entity_type="payment",
            entity_id=str(payment.id),
            details_json={"method": payment.method, "amount": float(payment.amount), "status": payment.status},
        )
    )
    await db.commit()

    if not is_gateway:
        await ws_manager.broadcast_event(
            tenant_id=str(ctx.tenant_id),
            branch_id=str(inv.branch_id),
            entity_id=str(payment.id),
            event_type="payment.completed",
            payload={
                "invoice_id": str(inv.id),
                "payment_id": str(payment.id),
                "amount": float(payment.amount),
                "balance_due": float(inv.balance_due),
                "settled": settled,
            },
        )

    return {
        "id": str(payment.id),
        "invoice_id": str(inv.id),
        "method": payment.method,
        "amount": float(payment.amount),
        "status": payment.status,
        "gateway_order_id": payment.gateway_order_id,
        "invoice_status": inv.status,
        "balance_due": float(inv.balance_due),
    }


@router.post("/webhook/{provider}")
async def payment_webhook(
    provider: str,
    request: Request,
    x_razorpay_signature: Optional[str] = Header(default=None),
    x_webhook_signature: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    raw_body = await request.body()
    sig = x_razorpay_signature or x_webhook_signature or ""
    secret = settings.RAZORPAY_WEBHOOK_SECRET if provider == "razorpay" else settings.CASHFREE_SECRET_KEY
    if not verify_hmac_signature(raw_body, sig, secret):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    data = json.loads(raw_body.decode("utf-8"))
    event_id = str(data.get("event_id") or data.get("id") or "")
    if not event_id:
        raise HTTPException(status_code=400, detail="Missing event_id")

    # Idempotency check
    existing_evt = (
        await db.execute(
            select(PaymentWebhookEvent).where(
                PaymentWebhookEvent.provider == provider,
                PaymentWebhookEvent.event_id == event_id,
            )
        )
    ).scalar_one_or_none()
    if existing_evt:
        return {"status": "already_processed", "event_id": event_id}

    db.add(
        PaymentWebhookEvent(
            provider=provider,
            event_id=event_id,
            signature_verified=True,
            payload_json=data,
        )
    )

    gateway_order_id = data.get("gateway_order_id")
    payment = None
    if gateway_order_id:
        payment = (
            await db.execute(select(Payment).where(Payment.gateway_order_id == gateway_order_id))
        ).scalar_one_or_none()
    if payment and payment.status != "SUCCESS":
        if data.get("status") == "captured":
            payment.status = "SUCCESS"
            payment.gateway_payment_id = data.get("gateway_payment_id")
            payment.paid_at = utcnow()
            inv = (await db.execute(select(Invoice).where(Invoice.id == payment.invoice_id))).scalar_one()
            db.add(
                PaymentAllocation(
                    tenant_id=inv.tenant_id,
                    payment_id=payment.id,
                    invoice_id=inv.id,
                    amount=payment.amount,
                )
            )
            inv.paid_total = (Decimal(inv.paid_total) + Decimal(payment.amount)).quantize(Decimal("0.01"))
            inv.balance_due = (Decimal(inv.grand_total) - Decimal(inv.paid_total)).quantize(Decimal("0.01"))
            await _settle_invoice_if_paid(db, inv, None)
        elif data.get("status") == "failed":
            payment.status = "FAILED"

    await db.commit()
    return {"status": "processed", "event_id": event_id}


@router.post("/{payment_id}/refund", status_code=201)
async def refund_payment(
    payment_id: uuid.UUID,
    payload: RefundCreate,
    ctx: TenantContext = Depends(require_permission("billing:refund")),
    db: AsyncSession = Depends(get_db),
):
    payment = (
        await db.execute(
            select(Payment).where(Payment.id == payment_id, Payment.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not payment or payment.status not in ("SUCCESS", "PARTIALLY_REFUNDED"):
        raise HTTPException(status_code=400, detail="Payment is not eligible for refund")
    if payload.amount > payment.amount:
        raise HTTPException(status_code=400, detail="Refund exceeds payment amount")

    refund = Refund(
        tenant_id=ctx.tenant_id,
        payment_id=payment.id,
        invoice_id=payment.invoice_id,
        amount=payload.amount,
        reason=payload.reason,
        processed_by_user_id=ctx.user.id,
    )
    db.add(refund)
    payment.status = "REFUNDED" if payload.amount == payment.amount else "PARTIALLY_REFUNDED"

    inv = (await db.execute(select(Invoice).where(Invoice.id == payment.invoice_id))).scalar_one()
    if payload.amount == inv.paid_total:
        inv.status = "refunded"

    db.add(
        AuditLog(
            tenant_id=ctx.tenant_id,
            user_id=ctx.user.id,
            action="payment.refunded",
            entity_type="refund",
            entity_id=str(payment.id),
            details_json={"amount": float(payload.amount), "reason": payload.reason},
        )
    )
    await db.commit()
    return {"refund_id": str(refund.id), "payment_status": payment.status, "amount": float(refund.amount)}


# ---------------------------------------------------------------------------
# Public Customer QR Online UPI Payment Endpoints
# ---------------------------------------------------------------------------

class PublicUPIInitiateRequest(BaseModel):
    amount: Optional[Decimal] = Field(default=None, gt=0)


def _upi_svg_data_url(upi_uri: str) -> str:
    img = qrcode.make(upi_uri, image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return f"data:image/svg+xml;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"


@router.post("/public/sessions/{session_token}/bill")
async def public_get_or_create_bill(session_token: str, db: AsyncSession = Depends(get_db)):
    session = (
        await db.execute(
            select(TableSession).where(
                TableSession.session_token == session_token,
                TableSession.status.in_(["active", "bill_requested", "closed"]),
            )
        )
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Table session not found")

    inv = (
        await db.execute(
            select(Invoice)
            .where(Invoice.table_session_id == session.id, Invoice.status != "void")
            .order_by(Invoice.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if not inv:
        orders = (
            await db.execute(
                select(Order).where(
                    Order.table_session_id == session.id,
                    Order.status != "CANCELLED",
                    Order.is_held.is_(False),
                )
            )
        ).scalars().all()
        if not orders:
            raise HTTPException(status_code=400, detail="No billable orders in this session")

        tax_rule = (
            await db.execute(
                select(TaxRule)
                .where(TaxRule.tenant_id == session.tenant_id, TaxRule.is_default.is_(True))
                .limit(1)
            )
        ).scalar_one_or_none()
        cgst_rate = tax_rule.cgst_rate if tax_rule else Decimal("2.50")
        sgst_rate = tax_rule.sgst_rate if tax_rule else Decimal("2.50")
        sc_rate = tax_rule.service_charge_rate if tax_rule else Decimal("0.00")

        subtotal = sum((Decimal(o.subtotal) for o in orders), Decimal("0.00"))
        discount_total = min(sum((Decimal(o.discount_amount) for o in orders), Decimal("0.00")), subtotal)
        taxable = subtotal - discount_total
        cgst_total = (taxable * cgst_rate / Decimal("100")).quantize(Decimal("0.01"))
        sgst_total = (taxable * sgst_rate / Decimal("100")).quantize(Decimal("0.01"))
        sc_total = (taxable * sc_rate / Decimal("100")).quantize(Decimal("0.01"))
        grand_total = (taxable + cgst_total + sgst_total + sc_total).quantize(Decimal("0.01"))

        tenant = (await db.execute(select(Tenant).where(Tenant.id == session.tenant_id))).scalar_one_or_none()
        inv = Invoice(
            tenant_id=session.tenant_id,
            branch_id=session.branch_id,
            table_session_id=session.id,
            invoice_number=f"INV-{secrets.token_hex(4).upper()}",
            subtotal=subtotal,
            discount_total=discount_total,
            cgst_total=cgst_total,
            sgst_total=sgst_total,
            service_charge_total=sc_total,
            grand_total=grand_total,
            paid_total=Decimal("0.00"),
            balance_due=grand_total,
            status="issued",
            gstin_restaurant=tenant.gstin if tenant else None,
            finalized_at=utcnow(),
        )
        db.add(inv)
        await db.flush()
        for o in orders:
            for it in (await db.execute(select(OrderItem).where(OrderItem.order_id == o.id))).scalars().all():
                if it.status != "CANCELLED":
                    db.add(
                        InvoiceItem(
                            tenant_id=session.tenant_id,
                            invoice_id=inv.id,
                            description=it.item_name_snapshot,
                            quantity=it.quantity,
                            unit_price=it.unit_price_snapshot,
                            tax_rate=cgst_rate + sgst_rate,
                            line_total=it.line_total,
                        )
                    )
        await db.commit()

    items = (await db.execute(select(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))).scalars().all()
    return {
        "invoice_id": str(inv.id),
        "invoice_number": inv.invoice_number,
        "subtotal": float(inv.subtotal),
        "cgst_total": float(inv.cgst_total),
        "sgst_total": float(inv.sgst_total),
        "grand_total": float(inv.grand_total),
        "paid_total": float(inv.paid_total),
        "balance_due": float(inv.balance_due),
        "status": inv.status,
        "sandbox_enabled": settings.APP_ENV == "development",
        "items": [
            {"description": it.description, "quantity": it.quantity, "line_total": float(it.line_total)}
            for it in items
        ],
    }


@router.post("/public/sessions/{session_token}/pay-upi", status_code=201)
async def public_initiate_upi(
    session_token: str,
    payload: PublicUPIInitiateRequest,
    db: AsyncSession = Depends(get_db),
):
    session = (
        await db.execute(
            select(TableSession).where(
                TableSession.session_token == session_token,
                TableSession.status.in_(["active", "bill_requested"]),
            )
        )
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Active table session not found")

    inv = (
        await db.execute(
            select(Invoice)
            .where(Invoice.table_session_id == session.id, Invoice.status != "void")
            .order_by(Invoice.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if not inv or inv.balance_due <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail="No unpaid balance on this table")

    amt = payload.amount if payload.amount is not None else inv.balance_due
    if amt > inv.balance_due:
        raise HTTPException(status_code=400, detail="Amount exceeds balance due")

    tenant = (await db.execute(select(Tenant).where(Tenant.id == session.tenant_id))).scalar_one()
    gw_ord_id = f"upi_ord_{secrets.token_hex(6)}"
    payment = Payment(
        tenant_id=session.tenant_id,
        branch_id=session.branch_id,
        invoice_id=inv.id,
        table_session_id=session.id,
        method="upi",
        amount=amt,
        status="INITIATED",
        gateway_order_id=gw_ord_id,
    )
    db.add(payment)
    await db.commit()

    vpa = tenant.settings_json.get("upi_vpa", "paakghar@upi") if tenant.settings_json else "paakghar@upi"
    upi_uri = f"upi://pay?pa={vpa}&pn={tenant.name}&tr={gw_ord_id}&am={float(amt):.2f}&cu=INR"
    return {
        "payment_id": str(payment.id),
        "gateway_order_id": gw_ord_id,
        "amount": float(amt),
        "status": payment.status,
        "upi_uri": upi_uri,
        "upi_qr_data_url": _upi_svg_data_url(upi_uri),
        "sandbox_enabled": settings.APP_ENV == "development",
    }


@router.post("/public/sessions/{session_token}/sandbox-verify/{payment_id}")
async def public_sandbox_verify_upi(
    session_token: str,
    payment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Development-only sandbox settlement simulator (disabled in production)."""
    if settings.APP_ENV == "production":
        raise HTTPException(status_code=403, detail="Sandbox verification disabled in production")

    session = (
        await db.execute(select(TableSession).where(TableSession.session_token == session_token))
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    payment = (
        await db.execute(
            select(Payment).where(Payment.id == payment_id, Payment.table_session_id == session.id)
        )
    ).scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    if payment.status == "SUCCESS":
        inv = (await db.execute(select(Invoice).where(Invoice.id == payment.invoice_id))).scalar_one()
        return {"status": "SUCCESS", "invoice_status": inv.status, "balance_due": float(inv.balance_due)}

    payment.status = "SUCCESS"
    payment.gateway_payment_id = f"upi_txn_{secrets.token_hex(5)}"
    payment.paid_at = utcnow()
    inv = (await db.execute(select(Invoice).where(Invoice.id == payment.invoice_id))).scalar_one()
    db.add(
        PaymentAllocation(
            tenant_id=inv.tenant_id,
            payment_id=payment.id,
            invoice_id=inv.id,
            amount=payment.amount,
        )
    )
    inv.paid_total = (Decimal(inv.paid_total) + Decimal(payment.amount)).quantize(Decimal("0.01"))
    inv.balance_due = (Decimal(inv.grand_total) - Decimal(inv.paid_total)).quantize(Decimal("0.01"))
    settled = await _settle_invoice_if_paid(db, inv, None)
    await db.commit()

    await ws_manager.broadcast_event(
        tenant_id=str(inv.tenant_id),
        branch_id=str(inv.branch_id),
        entity_id=str(payment.id),
        event_type="payment.completed",
        payload={
            "invoice_id": str(inv.id),
            "payment_id": str(payment.id),
            "amount": float(payment.amount),
            "balance_due": float(inv.balance_due),
            "settled": settled,
        },
    )
    return {"status": "SUCCESS", "invoice_status": inv.status, "balance_due": float(inv.balance_due)}
