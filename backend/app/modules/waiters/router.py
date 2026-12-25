"""Waiter notifications and serve confirmation APIs."""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.events import ws_manager
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.audit.models import Notification
from app.modules.orders.models import Order, OrderItem, OrderStatusHistory

router = APIRouter(tags=["Waiters & Notifications"])


@router.get("/notifications")
async def list_notifications(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Notification).where(Notification.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(Notification.branch_id == branch_id)
    rows = (await db.execute(q.order_by(Notification.created_at.desc()).limit(30))).scalars().all()
    unread = sum(1 for n in rows if not n.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": str(n.id),
                "title": n.title,
                "body": n.body,
                "event_type": n.event_type,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ],
    }


@router.post("/notifications/{notif_id}/read")
async def mark_notification_read(
    notif_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    n = (
        await db.execute(
            select(Notification).where(Notification.id == notif_id, Notification.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    await db.commit()
    return {"id": str(n.id), "is_read": True}


@router.post("/notifications/read-all")
async def mark_all_notifications_read(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Notification).where(Notification.tenant_id == ctx.tenant_id, Notification.is_read.is_(False))
    if branch_id:
        q = q.where(Notification.branch_id == branch_id)
    rows = (await db.execute(q)).scalars().all()
    for n in rows:
        n.is_read = True
    await db.commit()
    return {"marked_read": len(rows)}


@router.get("/waiters/notifications")
async def list_waiter_notifications(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("waiter:operate")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Notification).where(Notification.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(Notification.branch_id == branch_id)
    rows = (await db.execute(q.order_by(Notification.created_at.desc()).limit(50))).scalars().all()
    return [
        {
            "id": str(n.id),
            "title": n.title,
            "body": n.body,
            "event_type": n.event_type,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/waiters/orders/{order_id}/serve")
async def mark_order_served(
    order_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("waiter:operate")),
    db: AsyncSession = Depends(get_db),
):
    order = (
        await db.execute(select(Order).where(Order.id == order_id, Order.tenant_id == ctx.tenant_id))
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    ctx.check_branch_access(order.branch_id)

    prev = order.status
    order.status = "SERVED"
    items = (await db.execute(select(OrderItem).where(OrderItem.order_id == order.id))).scalars().all()
    for it in items:
        if it.status != "CANCELLED":
            it.status = "SERVED"
    db.add(
        OrderStatusHistory(
            tenant_id=ctx.tenant_id,
            order_id=order.id,
            from_status=prev,
            to_status="SERVED",
            changed_by_user_id=ctx.user.id,
            reason="Served by waiter",
        )
    )
    await db.commit()
    await ws_manager.broadcast_event(
        tenant_id=str(ctx.tenant_id),
        branch_id=str(order.branch_id),
        entity_id=str(order.id),
        event_type="order.served",
        payload={"order_id": str(order.id), "order_number": order.order_number},
    )
    return {"id": str(order.id), "status": "SERVED"}

