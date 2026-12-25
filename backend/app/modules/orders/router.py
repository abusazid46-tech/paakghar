"""Orders, POS, and Public Customer Ordering APIs."""
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.events import ws_manager
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.orders.models import Order, OrderItem, OrderStatusHistory
from app.modules.orders.service import create_order_tx
from app.modules.tables.models import TableSession

router = APIRouter(tags=["Orders & POS"])


class OrderItemIn(BaseModel):
    menu_item_id: uuid.UUID
    variant_id: Optional[uuid.UUID] = None
    modifier_ids: List[uuid.UUID] = Field(default_factory=list)
    quantity: int = Field(default=1, ge=1, le=50)
    notes: Optional[str] = None


class StaffOrderCreate(BaseModel):
    branch_id: uuid.UUID
    table_id: Optional[uuid.UUID] = None
    table_session_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    order_type: str = Field(default="dine_in", pattern="^(dine_in|takeaway|pickup|delivery)$")
    source: str = Field(default="pos", pattern="^(pos|waiter)$")
    items: List[OrderItemIn]
    notes: Optional[str] = None
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    idempotency_key: Optional[str] = None
    is_held: bool = False


class PublicOrderCreate(BaseModel):
    session_token: str
    items: List[OrderItemIn]
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None


class OrderStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(NEW|ACCEPTED|PREPARING|READY|SERVED|CANCELLED)$")
    reason: Optional[str] = None


@router.post("/orders", status_code=201)
async def create_order(
    payload: StaffOrderCreate,
    ctx: TenantContext = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    ctx.check_branch_access(payload.branch_id)
    return await create_order_tx(
        db,
        tenant_id=ctx.tenant_id,
        branch_id=payload.branch_id,
        items_payload=[i.model_dump() for i in payload.items],
        order_type=payload.order_type,
        source=payload.source,
        table_id=payload.table_id,
        table_session_id=payload.table_session_id,
        customer_id=payload.customer_id,
        notes=payload.notes,
        discount_amount=payload.discount_amount,
        idempotency_key=payload.idempotency_key,
        changed_by_user_id=ctx.user.id,
        is_held=payload.is_held,
    )


@router.get("/orders")
async def list_orders(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    status: Optional[str] = Query(default=None),
    is_held: Optional[bool] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Order).where(Order.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(Order.branch_id == branch_id)
    elif ctx.allowed_branch_ids is not None:
        q = q.where(Order.branch_id.in_(ctx.allowed_branch_ids))
    if status:
        q = q.where(Order.status == status)
    if is_held is not None:
        q = q.where(Order.is_held == is_held)

    orders = (await db.execute(q.order_by(Order.created_at.desc()).limit(100))).scalars().all()
    result = []
    for o in orders:
        items = (await db.execute(select(OrderItem).where(OrderItem.order_id == o.id))).scalars().all()
        result.append(
            {
                "id": str(o.id),
                "order_number": o.order_number,
                "branch_id": str(o.branch_id),
                "table_id": str(o.table_id) if o.table_id else None,
                "table_session_id": str(o.table_session_id) if o.table_session_id else None,
                "order_type": o.order_type,
                "source": o.source,
                "status": o.status,
                "is_held": o.is_held,
                "subtotal": float(o.subtotal),
                "tax_amount": float(o.tax_amount),
                "total_amount": float(o.total_amount),
                "created_at": o.created_at.isoformat(),
                "items": [
                    {
                        "id": str(it.id),
                        "name": it.item_name_snapshot,
                        "variant": it.variant_name_snapshot,
                        "quantity": it.quantity,
                        "unit_price": float(it.unit_price_snapshot),
                        "line_total": float(it.line_total),
                        "status": it.status,
                    }
                    for it in items
                ],
            }
        )
    return result


@router.patch("/orders/{order_id}/status")
async def update_order_status(
    order_id: uuid.UUID,
    payload: OrderStatusUpdate,
    ctx: TenantContext = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    order = (
        await db.execute(select(Order).where(Order.id == order_id, Order.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    ctx.check_branch_access(order.branch_id)

    prev = order.status
    order.status = payload.status
    db.add(
        OrderStatusHistory(
            tenant_id=ctx.tenant_id,
            order_id=order.id,
            from_status=prev,
            to_status=payload.status,
            changed_by_user_id=ctx.user.id,
            reason=payload.reason,
        )
    )
    await db.commit()
    await ws_manager.broadcast_event(
        tenant_id=str(ctx.tenant_id),
        branch_id=str(order.branch_id),
        entity_id=str(order.id),
        event_type=f"order.{payload.status.lower()}",
        payload={"order_id": str(order.id), "order_number": order.order_number, "status": payload.status},
    )
    return {"id": str(order.id), "status": order.status}


@router.post("/pos/orders/{order_id}/hold")
async def hold_pos_order(
    order_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("pos:operate")),
    db: AsyncSession = Depends(get_db),
):
    order = (
        await db.execute(select(Order).where(Order.id == order_id, Order.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.is_held = True
    await db.commit()
    return {"id": str(order.id), "is_held": True}


@router.post("/pos/orders/{order_id}/resume")
async def resume_pos_order(
    order_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("pos:operate")),
    db: AsyncSession = Depends(get_db),
):
    order = (
        await db.execute(select(Order).where(Order.id == order_id, Order.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.is_held = False
    await db.commit()
    return {"id": str(order.id), "is_held": False}


@router.post("/public/orders", status_code=201)
async def create_public_qr_order(payload: PublicOrderCreate, db: AsyncSession = Depends(get_db)):
    session = (
        await db.execute(
            select(TableSession).where(
                TableSession.session_token == payload.session_token,
                TableSession.status.in_(["active", "bill_requested"]),
            )
        )
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Active table session not found")

    return await create_order_tx(
        db,
        tenant_id=session.tenant_id,
        branch_id=session.branch_id,
        items_payload=[i.model_dump() for i in payload.items],
        order_type="dine_in",
        source="qr",
        table_id=session.table_id,
        table_session_id=session.id,
        notes=payload.notes,
        idempotency_key=payload.idempotency_key,
    )


@router.get("/public/sessions/{session_token}/orders")
async def get_public_session_orders(session_token: str, db: AsyncSession = Depends(get_db)):
    session = (
        await db.execute(select(TableSession).where(TableSession.session_token == session_token))
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    orders = (
        await db.execute(
            select(Order)
            .where(Order.table_session_id == session.id)
            .order_by(Order.created_at.desc())
        )
    ).scalars().all()
    res = []
    for o in orders:
        items = (await db.execute(select(OrderItem).where(OrderItem.order_id == o.id))).scalars().all()
        res.append(
            {
                "id": str(o.id),
                "order_number": o.order_number,
                "status": o.status,
                "total_amount": float(o.total_amount),
                "created_at": o.created_at.isoformat(),
                "items": [
                    {
                        "name": it.item_name_snapshot,
                        "variant": it.variant_name_snapshot,
                        "quantity": it.quantity,
                        "status": it.status,
                        "line_total": float(it.line_total),
                    }
                    for it in items
                ],
            }
        )
    return {"session_id": str(session.id), "session_status": session.status, "orders": res}

