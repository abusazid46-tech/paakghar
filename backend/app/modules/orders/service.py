"""Transactional Order & Kitchen Ticket Routing Service."""
import secrets
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import ws_manager
from app.modules.audit.models import Notification
from app.modules.billing.models import TaxRule
from app.modules.kitchen.models import KitchenStation, KitchenTicket, KitchenTicketItem
from app.modules.menu.models import MenuItem, MenuVariant, Modifier
from app.modules.orders.models import Order, OrderItem, OrderItemModifier, OrderStatusHistory
from app.modules.tables.models import DiningTable, TableSession


async def create_order_tx(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    branch_id: uuid.UUID,
    items_payload: List[dict],
    order_type: str = "dine_in",
    source: str = "pos",
    table_id: Optional[uuid.UUID] = None,
    table_session_id: Optional[uuid.UUID] = None,
    customer_id: Optional[uuid.UUID] = None,
    notes: Optional[str] = None,
    discount_amount: Decimal = Decimal("0.00"),
    idempotency_key: Optional[str] = None,
    changed_by_user_id: Optional[uuid.UUID] = None,
    is_held: bool = False,
) -> dict:
    if not items_payload:
        raise HTTPException(status_code=400, detail="Order must contain at least one item")

    # Idempotency check (prevents duplicate orders on offline POS sync / network retry)
    if idempotency_key:
        existing = (
            await db.execute(
                select(Order).where(
                    Order.tenant_id == tenant_id, Order.idempotency_key == idempotency_key
                )
            )
        ).scalar_one_or_none()
        if existing:
            return {
                "id": str(existing.id),
                "order_number": existing.order_number,
                "status": existing.status,
                "total_amount": float(existing.total_amount),
                "idempotent_replay": True,
            }

    # Ensure table session if dine_in with table_id
    if table_id and not table_session_id:
        table = (
            await db.execute(
                select(DiningTable).where(DiningTable.id == table_id, DiningTable.tenant_id == tenant_id)
            )
        ).scalar_one_or_none()
        if not table:
            raise HTTPException(status_code=404, detail="Table not found")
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
                tenant_id=tenant_id,
                branch_id=branch_id,
                table_id=table.id,
                session_token=secrets.token_urlsafe(24),
                status="active",
            )
            table.status = "occupied"
            db.add(session)
            await db.flush()
        table_session_id = session.id

    # Default kitchen station fallback for branch
    main_station = (
        await db.execute(
            select(KitchenStation).where(
                KitchenStation.branch_id == branch_id,
                KitchenStation.tenant_id == tenant_id,
                KitchenStation.is_active.is_(True),
            ).order_by(KitchenStation.code == "MAIN")
        )
    ).scalars().first()

    # Tax rule lookup
    tax_rule = (
        await db.execute(
            select(TaxRule)
            .where(TaxRule.tenant_id == tenant_id, TaxRule.is_default.is_(True))
            .limit(1)
        )
    ).scalar_one_or_none()
    tax_pct = (
        (tax_rule.cgst_rate + tax_rule.sgst_rate + tax_rule.igst_rate)
        if tax_rule
        else Decimal("5.00")
    )
    sc_pct = tax_rule.service_charge_rate if tax_rule else Decimal("0.00")

    order_number = f"ORD-{secrets.token_hex(3).upper()}"
    order = Order(
        tenant_id=tenant_id,
        branch_id=branch_id,
        table_session_id=table_session_id,
        table_id=table_id,
        customer_id=customer_id,
        order_number=order_number,
        order_type=order_type,
        source=source,
        status="NEW",
        is_held=is_held,
        notes=notes,
        idempotency_key=idempotency_key,
    )
    db.add(order)
    await db.flush()

    subtotal = Decimal("0.00")
    items_by_station: dict[uuid.UUID, list[OrderItem]] = {}

    for item_in in items_payload:
        menu_item_id = uuid.UUID(str(item_in["menu_item_id"]))
        menu_item = (
            await db.execute(
                select(MenuItem).where(
                    MenuItem.id == menu_item_id,
                    MenuItem.tenant_id == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if not menu_item or not menu_item.is_available:
            raise HTTPException(
                status_code=400, detail=f"Menu item {menu_item_id} is unavailable"
            )

        unit_price = Decimal(menu_item.base_price)
        variant_name = None
        variant_id = None
        if item_in.get("variant_id"):
            vid = uuid.UUID(str(item_in["variant_id"]))
            variant = (
                await db.execute(
                    select(MenuVariant).where(
                        MenuVariant.id == vid,
                        MenuVariant.menu_item_id == menu_item.id,
                        MenuVariant.tenant_id == tenant_id,
                    )
                )
            ).scalar_one_or_none()
            if not variant:
                raise HTTPException(status_code=404, detail="Variant not found")
            unit_price += Decimal(variant.price_delta)
            variant_name = variant.name
            variant_id = variant.id

        mod_records = []
        for mid_raw in item_in.get("modifier_ids", []):
            mid = uuid.UUID(str(mid_raw))
            mod = (
                await db.execute(
                    select(Modifier).where(Modifier.id == mid, Modifier.tenant_id == tenant_id)
                )
            ).scalar_one_or_none()
            if mod:
                unit_price += Decimal(mod.price)
                mod_records.append(mod)

        qty = int(item_in.get("quantity", 1))
        if qty < 1:
            raise HTTPException(status_code=400, detail="Quantity must be >= 1")

        line_total = (unit_price * qty).quantize(Decimal("0.01"))
        subtotal += line_total

        station_id = menu_item.kitchen_station_id or (main_station.id if main_station else None)
        oi = OrderItem(
            tenant_id=tenant_id,
            order_id=order.id,
            menu_item_id=menu_item.id,
            variant_id=variant_id,
            item_name_snapshot=menu_item.name,
            variant_name_snapshot=variant_name,
            unit_price_snapshot=unit_price,
            quantity=qty,
            line_total=line_total,
            kitchen_station_id=station_id,
            status="NEW",
            notes=item_in.get("notes"),
        )
        db.add(oi)
        await db.flush()

        for mod in mod_records:
            db.add(
                OrderItemModifier(
                    tenant_id=tenant_id,
                    order_item_id=oi.id,
                    modifier_id=mod.id,
                    name_snapshot=mod.name,
                    price_snapshot=mod.price,
                )
            )

        if station_id:
            items_by_station.setdefault(station_id, []).append(oi)

    discount_amt = min(Decimal(discount_amount), subtotal)
    taxable = subtotal - discount_amt
    tax_amt = (taxable * tax_pct / Decimal("100")).quantize(Decimal("0.01"))
    sc_amt = (taxable * sc_pct / Decimal("100")).quantize(Decimal("0.01"))
    total_amt = (taxable + tax_amt + sc_amt).quantize(Decimal("0.01"))

    order.subtotal = subtotal
    order.discount_amount = discount_amt
    order.tax_amount = tax_amt
    order.service_charge = sc_amt
    order.total_amount = total_amt

    db.add(
        OrderStatusHistory(
            tenant_id=tenant_id,
            order_id=order.id,
            from_status=None,
            to_status="NEW",
            changed_by_user_id=changed_by_user_id,
            reason=f"Created via {source}",
        )
    )

    # Route to Kitchen Stations (if not held)
    tickets_created = []
    if not is_held:
        for st_id, st_items in items_by_station.items():
            ticket = KitchenTicket(
                tenant_id=tenant_id,
                branch_id=branch_id,
                order_id=order.id,
                station_id=st_id,
                ticket_number=f"KOT-{secrets.token_hex(2).upper()}",
                status="NEW",
            )
            db.add(ticket)
            await db.flush()
            for oi in st_items:
                db.add(
                    KitchenTicketItem(
                        tenant_id=tenant_id,
                        ticket_id=ticket.id,
                        order_item_id=oi.id,
                        status="NEW",
                    )
                )
            tickets_created.append(str(ticket.id))

        if source == "qr":
            db.add(
                Notification(
                    tenant_id=tenant_id,
                    branch_id=branch_id,
                    target_role="waiter",
                    title=f"New QR Order {order.order_number}",
                    body=f"₹{float(total_amt):.2f} • {len(items_payload)} items",
                    event_type="order.created",
                )
            )

    await db.commit()

    if not is_held:
        await ws_manager.broadcast_event(
            tenant_id=str(tenant_id),
            branch_id=str(branch_id),
            entity_id=str(order.id),
            event_type="order.created",
            payload={
                "order_id": str(order.id),
                "order_number": order.order_number,
                "source": source,
                "total_amount": float(total_amt),
                "ticket_ids": tickets_created,
            },
        )

    return {
        "id": str(order.id),
        "order_number": order.order_number,
        "status": order.status,
        "subtotal": float(subtotal),
        "tax_amount": float(tax_amt),
        "total_amount": float(total_amt),
        "table_session_id": str(table_session_id) if table_session_id else None,
        "ticket_ids": tickets_created,
        "idempotent_replay": False,
    }

