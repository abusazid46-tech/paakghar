"""Tables, Floor Sections, QR Codes, Table Sessions, and Public QR Resolution."""
import base64
import io
import secrets
import uuid
from typing import Optional

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, utcnow
from app.core.events import ws_manager
from app.core.permissions import require_permission
from app.core.security import generate_qr_token
from app.core.tenant_context import TenantContext
from app.modules.audit.models import AuditLog, Notification
from app.modules.billing.models import Invoice
from app.modules.branches.models import Branch
from app.modules.orders.models import Order
from app.modules.payments.models import Payment
from app.modules.tables.models import DiningTable, FloorSection, QRCode, TableSession
from app.modules.tenants.models import Tenant

router = APIRouter(tags=["Tables & QR"])


class TableCreate(BaseModel):
    branch_id: uuid.UUID
    table_number: str = Field(..., min_length=1, max_length=30)
    capacity: int = Field(default=4, ge=1, le=30)
    section_name: Optional[str] = None


class TableUpdate(BaseModel):
    table_number: Optional[str] = Field(default=None, min_length=1, max_length=30)
    capacity: Optional[int] = Field(default=None, ge=1, le=30)
    status: Optional[str] = Field(default=None, pattern="^(available|occupied|reserved|bill_requested|cleaning)$")
    section_name: Optional[str] = None


class QRResolveRequest(BaseModel):
    token: str = Field(..., min_length=8)
    guest_count: int = Field(default=1, ge=1, le=30)


class AssistanceRequest(BaseModel):
    request_type: str = Field(..., pattern="^(waiter|water|assistance|bill)$")
    notes: Optional[str] = None


class TransferTableRequest(BaseModel):
    target_table_id: uuid.UUID


def _qr_data_url(url_or_token: str) -> str:
    img = qrcode.make(url_or_token, image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


@router.get("/tables")
async def list_tables(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("tables:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(DiningTable).where(DiningTable.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(DiningTable.branch_id == branch_id)
    elif ctx.allowed_branch_ids is not None:
        q = q.where(DiningTable.branch_id.in_(ctx.allowed_branch_ids))

    tables = (await db.execute(q.order_by(DiningTable.table_number))).scalars().all()
    result = []
    for t in tables:
        qr = (
            await db.execute(
                select(QRCode).where(QRCode.table_id == t.id, QRCode.is_active.is_(True)).limit(1)
            )
        ).scalar_one_or_none()
        active_session = (
            await db.execute(
                select(TableSession).where(
                    TableSession.table_id == t.id,
                    TableSession.status.in_(["active", "bill_requested"]),
                ).limit(1)
            )
        ).scalar_one_or_none()
        sec_name = None
        if t.section_id:
            sec = (await db.execute(select(FloorSection).where(FloorSection.id == t.section_id))).scalar_one_or_none()
            sec_name = sec.name if sec else None
        order_total = 0.0
        if active_session:
            sess_orders = (
                await db.execute(
                    select(Order).where(
                        Order.table_session_id == active_session.id,
                        Order.status != "CANCELLED",
                        Order.is_held.is_(False),
                    )
                )
            ).scalars().all()
            order_total = round(sum(float(o.total_amount) for o in sess_orders), 2)
        result.append(
            {
                "id": str(t.id),
                "branch_id": str(t.branch_id),
                "table_number": t.table_number,
                "capacity": t.capacity,
                "status": t.status,
                "section_name": sec_name,
                "qr_token": qr.token if qr else None,
                "qr_image_data_url": _qr_data_url(qr.token) if qr else None,
                "active_session_id": str(active_session.id) if active_session else None,
                "active_order_total": order_total,
            }
        )
    return result


@router.patch("/tables/{table_id}")
async def update_table(
    table_id: uuid.UUID,
    payload: TableUpdate,
    ctx: TenantContext = Depends(require_permission("tables:write")),
    db: AsyncSession = Depends(get_db),
):
    table = (
        await db.execute(
            select(DiningTable).where(DiningTable.id == table_id, DiningTable.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    ctx.check_branch_access(table.branch_id)
    if payload.table_number is not None:
        table.table_number = payload.table_number
    if payload.capacity is not None:
        table.capacity = payload.capacity
    if payload.status is not None:
        table.status = payload.status
    if payload.section_name is not None:
        sec = (
            await db.execute(
                select(FloorSection).where(
                    FloorSection.branch_id == table.branch_id,
                    FloorSection.name == payload.section_name,
                )
            )
        ).scalar_one_or_none()
        if not sec:
            sec = FloorSection(tenant_id=ctx.tenant_id, branch_id=table.branch_id, name=payload.section_name)
            db.add(sec)
            await db.flush()
        table.section_id = sec.id
    await db.commit()
    return {"id": str(table.id), "table_number": table.table_number, "capacity": table.capacity, "status": table.status}


@router.post("/tables", status_code=201)
async def create_table(
    payload: TableCreate,
    ctx: TenantContext = Depends(require_permission("tables:write")),
    db: AsyncSession = Depends(get_db),
):
    ctx.check_branch_access(payload.branch_id)
    branch = (
        await db.execute(
            select(Branch).where(Branch.id == payload.branch_id, Branch.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not branch:
        raise HTTPException(status_code=404, detail="Branch not found")

    exists = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.branch_id == payload.branch_id,
                DiningTable.table_number == payload.table_number,
            )
        )
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="Table number already exists in this branch")

    section_id = None
    if payload.section_name:
        sec = (
            await db.execute(
                select(FloorSection).where(
                    FloorSection.branch_id == payload.branch_id,
                    FloorSection.name == payload.section_name,
                )
            )
        ).scalar_one_or_none()
        if not sec:
            sec = FloorSection(
                tenant_id=ctx.tenant_id, branch_id=payload.branch_id, name=payload.section_name
            )
            db.add(sec)
            await db.flush()
        section_id = sec.id

    table = DiningTable(
        tenant_id=ctx.tenant_id,
        branch_id=payload.branch_id,
        section_id=section_id,
        table_number=payload.table_number,
        capacity=payload.capacity,
    )
    db.add(table)
    await db.flush()

    qr_token = generate_qr_token()
    qr = QRCode(
        tenant_id=ctx.tenant_id,
        branch_id=payload.branch_id,
        table_id=table.id,
        token=qr_token,
        is_active=True,
    )
    db.add(qr)
    await db.commit()
    return {
        "id": str(table.id),
        "branch_id": str(table.branch_id),
        "table_number": table.table_number,
        "capacity": table.capacity,
        "status": table.status,
        "qr_token": qr.token,
        "qr_image_data_url": _qr_data_url(qr.token),
    }


@router.post("/tables/{table_id}/qr")
async def regenerate_qr(
    table_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("tables:write")),
    db: AsyncSession = Depends(get_db),
):
    table = (
        await db.execute(
            select(DiningTable).where(DiningTable.id == table_id, DiningTable.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    ctx.check_branch_access(table.branch_id)

    old_qrs = (await db.execute(select(QRCode).where(QRCode.table_id == table.id))).scalars().all()
    for oq in old_qrs:
        oq.is_active = False

    new_qr = QRCode(
        tenant_id=ctx.tenant_id,
        branch_id=table.branch_id,
        table_id=table.id,
        token=generate_qr_token(),
        is_active=True,
    )
    db.add(new_qr)
    await db.commit()
    return {"table_id": str(table.id), "qr_token": new_qr.token, "qr_image_data_url": _qr_data_url(new_qr.token)}


@router.post("/tables/{table_id}/sessions", status_code=201)
async def open_table_session(
    table_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    table = (
        await db.execute(
            select(DiningTable).where(DiningTable.id == table_id, DiningTable.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    ctx.check_branch_access(table.branch_id)

    existing = (
        await db.execute(
            select(TableSession).where(
                TableSession.table_id == table.id,
                TableSession.status.in_(["active", "bill_requested"]),
            )
        )
    ).scalar_one_or_none()
    if existing:
        return {"id": str(existing.id), "session_token": existing.session_token, "status": existing.status}

    ts = TableSession(
        tenant_id=ctx.tenant_id,
        branch_id=table.branch_id,
        table_id=table.id,
        session_token=secrets.token_urlsafe(24),
        status="active",
    )
    table.status = "occupied"
    db.add(ts)
    await db.commit()
    await ws_manager.broadcast_event(
        tenant_id=str(ctx.tenant_id),
        branch_id=str(table.branch_id),
        entity_id=str(table.id),
        event_type="table.occupied",
        payload={"table_id": str(table.id), "table_number": table.table_number, "session_id": str(ts.id)},
    )
    return {"id": str(ts.id), "session_token": ts.session_token, "status": ts.status}


@router.post("/tables/{table_id}/transfer")
async def transfer_table(
    table_id: uuid.UUID,
    payload: TransferTableRequest,
    ctx: TenantContext = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    src_table = (
        await db.execute(
            select(DiningTable).where(DiningTable.id == table_id, DiningTable.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    dst_table = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.id == payload.target_table_id, DiningTable.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not src_table or not dst_table:
        raise HTTPException(status_code=404, detail="Source or target table not found")

    session = (
        await db.execute(
            select(TableSession).where(
                TableSession.table_id == src_table.id,
                TableSession.status.in_(["active", "bill_requested"]),
            )
        )
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=400, detail="Source table has no active session")

    session.table_id = dst_table.id
    orders = (await db.execute(select(Order).where(Order.table_session_id == session.id))).scalars().all()
    for o in orders:
        o.table_id = dst_table.id

    src_table.status = "available"
    dst_table.status = "occupied"
    await db.commit()
    return {"status": "transferred", "session_id": str(session.id), "new_table_id": str(dst_table.id)}


class MergeTableRequest(BaseModel):
    source_table_id: uuid.UUID


@router.post("/tables/{table_id}/merge")
async def merge_tables(
    table_id: uuid.UUID,
    payload: MergeTableRequest,
    ctx: TenantContext = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    """Merge source_table_id's active session, orders, invoices & payments into target table_id."""
    if table_id == payload.source_table_id:
        raise HTTPException(status_code=400, detail="Cannot merge a table into itself")

    target_table = (
        await db.execute(
            select(DiningTable).where(DiningTable.id == table_id, DiningTable.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    source_table = (
        await db.execute(
            select(DiningTable).where(
                DiningTable.id == payload.source_table_id, DiningTable.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not target_table or not source_table:
        raise HTTPException(status_code=404, detail="Source or target table not found")

    src_session = (
        await db.execute(
            select(TableSession).where(
                TableSession.table_id == source_table.id,
                TableSession.status.in_(["active", "bill_requested"]),
            )
        )
    ).scalar_one_or_none()
    if not src_session:
        raise HTTPException(status_code=400, detail="Source table has no active session to merge")

    tgt_session = (
        await db.execute(
            select(TableSession).where(
                TableSession.table_id == target_table.id,
                TableSession.status.in_(["active", "bill_requested"]),
            )
        )
    ).scalar_one_or_none()
    if not tgt_session:
        tgt_session = TableSession(
            tenant_id=ctx.tenant_id,
            branch_id=target_table.branch_id,
            table_id=target_table.id,
            session_token=secrets.token_urlsafe(24),
            status="active",
        )
        db.add(tgt_session)
        await db.flush()

    # Move all orders, invoices, and payments from src_session -> tgt_session
    for o in (await db.execute(select(Order).where(Order.table_session_id == src_session.id))).scalars().all():
        o.table_session_id = tgt_session.id
        o.table_id = target_table.id
    for inv in (await db.execute(select(Invoice).where(Invoice.table_session_id == src_session.id))).scalars().all():
        inv.table_session_id = tgt_session.id
    for p in (await db.execute(select(Payment).where(Payment.table_session_id == src_session.id))).scalars().all():
        p.table_session_id = tgt_session.id

    tgt_session.guest_count += src_session.guest_count
    src_session.status = "closed"
    src_session.closed_at = utcnow()
    source_table.status = "available"
    target_table.status = "occupied"

    db.add(
        AuditLog(
            tenant_id=ctx.tenant_id,
            user_id=ctx.user.id,
            action="table.merged",
            entity_type="table_session",
            entity_id=str(tgt_session.id),
            details_json={"source_table_id": str(source_table.id), "target_table_id": str(target_table.id)},
        )
    )
    await db.commit()
    await ws_manager.broadcast_event(
        tenant_id=str(ctx.tenant_id),
        branch_id=str(source_table.branch_id),
        entity_id=str(source_table.id),
        event_type="table.available",
        payload={"table_id": str(source_table.id), "merged_into": str(target_table.id)},
    )
    return {
        "status": "merged",
        "target_session_id": str(tgt_session.id),
        "closed_source_session_id": str(src_session.id),
    }


@router.post("/sessions/{session_id}/request-bill")
async def staff_request_bill(
    session_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("orders:write")),
    db: AsyncSession = Depends(get_db),
):
    session = (
        await db.execute(
            select(TableSession).where(TableSession.id == session_id, TableSession.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Table session not found")

    table = (await db.execute(select(DiningTable).where(DiningTable.id == session.table_id))).scalar_one()
    session.status = "bill_requested"
    table.status = "bill_requested"
    await db.commit()
    await ws_manager.broadcast_event(
        tenant_id=str(ctx.tenant_id),
        branch_id=str(session.branch_id),
        entity_id=str(session.id),
        event_type="table.bill_requested",
        payload={"session_id": str(session.id), "table_id": str(table.id), "table_number": table.table_number},
    )
    return {"session_id": str(session.id), "status": session.status}


@router.post("/qr/resolve")
async def resolve_qr(payload: QRResolveRequest, db: AsyncSession = Depends(get_db)):
    qr = (
        await db.execute(select(QRCode).where(QRCode.token == payload.token, QRCode.is_active.is_(True)))
    ).scalar_one_or_none()
    if not qr:
        raise HTTPException(status_code=404, detail="Invalid or inactive QR code")

    tenant = (await db.execute(select(Tenant).where(Tenant.id == qr.tenant_id))).scalar_one_or_none()
    if not tenant or tenant.status == "suspended":
        raise HTTPException(status_code=403, detail="Restaurant is currently unavailable")

    branch = (await db.execute(select(Branch).where(Branch.id == qr.branch_id))).scalar_one()
    table = (await db.execute(select(DiningTable).where(DiningTable.id == qr.table_id))).scalar_one()

    qr.scan_count += 1

    session = (
        await db.execute(
            select(TableSession).where(
                TableSession.table_id == table.id,
                TableSession.status.in_(["active", "bill_requested"]),
            )
        )
    ).scalar_one_or_none()
    if not session:
        session = TableSession(
            tenant_id=tenant.id,
            branch_id=branch.id,
            table_id=table.id,
            session_token=secrets.token_urlsafe(24),
            status="active",
            guest_count=payload.guest_count,
        )
        table.status = "occupied"
        db.add(session)
        await db.flush()
        await ws_manager.broadcast_event(
            tenant_id=str(tenant.id),
            branch_id=str(branch.id),
            entity_id=str(table.id),
            event_type="table.occupied",
            payload={"table_id": str(table.id), "table_number": table.table_number, "session_id": str(session.id)},
        )

    await db.commit()
    return {
        "session_id": str(session.id),
        "session_token": session.session_token,
        "restaurant": {
            "name": tenant.name,
            "slug": tenant.slug,
            "brand_name_assamese": tenant.brand_name_assamese,
            "primary_color": tenant.primary_color,
        },
        "branch": {"id": str(branch.id), "name": branch.name, "city": branch.city},
        "table": {"id": str(table.id), "table_number": table.table_number},
    }


@router.post("/public/sessions/{session_token}/assistance")
async def customer_request_assistance(
    session_token: str,
    payload: AssistanceRequest,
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

    table = (await db.execute(select(DiningTable).where(DiningTable.id == session.table_id))).scalar_one()
    event_type = "table.bill_requested" if payload.request_type == "bill" else "waiter.assistance_requested"
    if payload.request_type == "bill":
        session.status = "bill_requested"
        table.status = "bill_requested"

    notif = Notification(
        tenant_id=session.tenant_id,
        branch_id=session.branch_id,
        target_role="waiter",
        title=f"Table {table.table_number}: {payload.request_type.replace('_', ' ').title()}",
        body=payload.notes or f"Customer at Table {table.table_number} requested {payload.request_type}",
        event_type=event_type,
    )
    db.add(notif)
    await db.commit()

    await ws_manager.broadcast_event(
        tenant_id=str(session.tenant_id),
        branch_id=str(session.branch_id),
        entity_id=str(session.id),
        event_type=event_type,
        payload={
            "table_id": str(table.id),
            "table_number": table.table_number,
            "request_type": payload.request_type,
            "notes": payload.notes,
        },
    )
    return {"status": "sent", "event_type": event_type}
