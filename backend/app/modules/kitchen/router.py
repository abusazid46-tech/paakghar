"""Kitchen Display System (KDS) stations, tickets, and item-level status routing."""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, utcnow
from app.core.events import ws_manager
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.audit.models import Notification
from app.modules.kitchen.models import KitchenStation, KitchenTicket, KitchenTicketItem
from app.modules.orders.models import Order, OrderItem, OrderStatusHistory

router = APIRouter(prefix="/kitchen", tags=["Kitchen (KDS)"])


class StationCreate(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(..., min_length=2, max_length=80)
    code: str = Field(..., min_length=2, max_length=40)


class TicketItemStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(NEW|ACCEPTED|PREPARING|READY|CANCELLED)$")


@router.get("/stations")
async def list_stations(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("kitchen:operate")),
    db: AsyncSession = Depends(get_db),
):
    q = select(KitchenStation).where(KitchenStation.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(KitchenStation.branch_id == branch_id)
    rows = (await db.execute(q)).scalars().all()
    return [
        {"id": str(s.id), "branch_id": str(s.branch_id), "name": s.name, "code": s.code}
        for s in rows
    ]


@router.post("/stations", status_code=201)
async def create_station(
    payload: StationCreate,
    ctx: TenantContext = Depends(require_permission("kitchen:operate")),
    db: AsyncSession = Depends(get_db),
):
    ctx.check_branch_access(payload.branch_id)
    st = KitchenStation(
        tenant_id=ctx.tenant_id,
        branch_id=payload.branch_id,
        name=payload.name,
        code=payload.code.upper(),
    )
    db.add(st)
    await db.commit()
    return {"id": str(st.id), "name": st.name, "code": st.code}


@router.get("/tickets")
async def list_tickets(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    station_id: Optional[uuid.UUID] = Query(default=None),
    status: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("kitchen:operate")),
    db: AsyncSession = Depends(get_db),
):
    q = select(KitchenTicket).where(KitchenTicket.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(KitchenTicket.branch_id == branch_id)
    if station_id:
        q = q.where(KitchenTicket.station_id == station_id)
    if status:
        q = q.where(KitchenTicket.status == status)

    tickets = (await db.execute(q.order_by(KitchenTicket.created_at.desc()).limit(100))).scalars().all()
    result = []
    for t in tickets:
        order = (await db.execute(select(Order).where(Order.id == t.order_id))).scalar_one_or_none()
        station = (await db.execute(select(KitchenStation).where(KitchenStation.id == t.station_id))).scalar_one_or_none()
        t_items = (
            await db.execute(
                select(KitchenTicketItem, OrderItem)
                .join(OrderItem, OrderItem.id == KitchenTicketItem.order_item_id)
                .where(KitchenTicketItem.ticket_id == t.id)
            )
        ).all()
        result.append(
            {
                "id": str(t.id),
                "ticket_number": t.ticket_number,
                "order_id": str(t.order_id),
                "order_number": order.order_number if order else None,
                "station_id": str(t.station_id),
                "station_name": station.name if station else None,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
                "items": [
                    {
                        "ticket_item_id": str(ti.id),
                        "order_item_id": str(oi.id),
                        "name": oi.item_name_snapshot,
                        "variant": oi.variant_name_snapshot,
                        "quantity": oi.quantity,
                        "notes": oi.notes,
                        "status": ti.status,
                    }
                    for ti, oi in t_items
                ],
            }
        )
    return result


@router.post("/tickets/{ticket_id}/accept")
async def accept_ticket(
    ticket_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("kitchen:operate")),
    db: AsyncSession = Depends(get_db),
):
    ticket = (
        await db.execute(
            select(KitchenTicket).where(
                KitchenTicket.id == ticket_id, KitchenTicket.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Kitchen ticket not found")
    if ctx.user.assigned_station_id and ticket.station_id != ctx.user.assigned_station_id:
        raise HTTPException(status_code=403, detail="Not authorized for this kitchen station")

    ticket.status = "ACCEPTED"
    ticket.accepted_at = utcnow()
    t_items = (
        await db.execute(select(KitchenTicketItem).where(KitchenTicketItem.ticket_id == ticket.id))
    ).scalars().all()
    for ti in t_items:
        if ti.status == "NEW":
            ti.status = "ACCEPTED"
            oi = (await db.execute(select(OrderItem).where(OrderItem.id == ti.order_item_id))).scalar_one()
            oi.status = "ACCEPTED"

    order = (await db.execute(select(Order).where(Order.id == ticket.order_id))).scalar_one()
    if order.status == "NEW":
        order.status = "ACCEPTED"
        db.add(
            OrderStatusHistory(
                tenant_id=ctx.tenant_id,
                order_id=order.id,
                from_status="NEW",
                to_status="ACCEPTED",
                changed_by_user_id=ctx.user.id,
                reason="Accepted by kitchen",
            )
        )
    await db.commit()
    await ws_manager.broadcast_event(
        tenant_id=str(ctx.tenant_id),
        branch_id=str(ticket.branch_id),
        entity_id=str(order.id),
        event_type="order.accepted",
        payload={"order_id": str(order.id), "ticket_id": str(ticket.id)},
    )
    return {"ticket_id": str(ticket.id), "status": ticket.status}


@router.patch("/tickets/{ticket_id}/items/{ticket_item_id}/status")
async def update_ticket_item_status(
    ticket_id: uuid.UUID,
    ticket_item_id: uuid.UUID,
    payload: TicketItemStatusUpdate,
    ctx: TenantContext = Depends(require_permission("kitchen:operate")),
    db: AsyncSession = Depends(get_db),
):
    ticket = (
        await db.execute(
            select(KitchenTicket).where(
                KitchenTicket.id == ticket_id, KitchenTicket.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if ctx.user.assigned_station_id and ticket.station_id != ctx.user.assigned_station_id:
        raise HTTPException(status_code=403, detail="Not authorized for this kitchen station")

    ti = (
        await db.execute(
            select(KitchenTicketItem).where(
                KitchenTicketItem.id == ticket_item_id, KitchenTicketItem.ticket_id == ticket.id
            )
        )
    ).scalar_one_or_none()
    if not ti:
        raise HTTPException(status_code=404, detail="Ticket item not found")

    ti.status = payload.status
    oi = (await db.execute(select(OrderItem).where(OrderItem.id == ti.order_item_id))).scalar_one()
    oi.status = payload.status

    # Check if all items in ticket are READY
    all_ticket_items = (
        await db.execute(select(KitchenTicketItem).where(KitchenTicketItem.ticket_id == ticket.id))
    ).scalars().all()
    active_ti = [x for x in all_ticket_items if x.status != "CANCELLED"]
    if active_ti and all(x.status == "READY" for x in active_ti):
        ticket.status = "READY"
        ticket.ready_at = utcnow()
    elif any(x.status == "PREPARING" for x in active_ti):
        ticket.status = "PREPARING"

    # Check if all non-cancelled items in the main Order are READY
    order = (await db.execute(select(Order).where(Order.id == ticket.order_id))).scalar_one()
    all_order_items = (
        await db.execute(select(OrderItem).where(OrderItem.order_id == order.id))
    ).scalars().all()
    active_oi = [x for x in all_order_items if x.status != "CANCELLED"]

    event_type = None
    if active_oi and all(x.status == "READY" for x in active_oi):
        prev = order.status
        order.status = "READY"
        db.add(
            OrderStatusHistory(
                tenant_id=ctx.tenant_id,
                order_id=order.id,
                from_status=prev,
                to_status="READY",
                changed_by_user_id=ctx.user.id,
                reason="All kitchen stations ready",
            )
        )
        db.add(
            Notification(
                tenant_id=ctx.tenant_id,
                branch_id=order.branch_id,
                target_role="waiter",
                title=f"Order {order.order_number} Ready",
                body="All items prepared and ready for service.",
                event_type="order.ready",
            )
        )
        event_type = "order.ready"
    elif payload.status == "PREPARING" and order.status in ("NEW", "ACCEPTED"):
        order.status = "PREPARING"
        event_type = "order.preparing"

    await db.commit()
    if event_type:
        await ws_manager.broadcast_event(
            tenant_id=str(ctx.tenant_id),
            branch_id=str(order.branch_id),
            entity_id=str(order.id),
            event_type=event_type,
            payload={"order_id": str(order.id), "order_number": order.order_number, "status": order.status},
        )
    return {"ticket_status": ticket.status, "order_status": order.status, "item_status": ti.status}

