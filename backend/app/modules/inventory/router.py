"""Inventory, Immutable Stock Ledger, Recipes (BOM), Suppliers, POs, Wastage."""
import secrets
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, utcnow
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.inventory.models import (
    GoodsReceipt,
    Ingredient,
    PurchaseOrder,
    PurchaseOrderItem,
    Recipe,
    RecipeIngredient,
    StockMovement,
    Supplier,
    WastageRecord,
)

router = APIRouter(tags=["Inventory & Purchasing"])


class IngredientCreate(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=150)
    category: str = "General"
    unit: str = Field(default="g", pattern="^(g|kg|ml|l|pcs)$")
    opening_stock: Decimal = Field(default=Decimal("0.000"), ge=0)
    reorder_level: Decimal = Field(default=Decimal("100.000"), ge=0)
    cost_per_unit: Decimal = Field(default=Decimal("0.0000"), ge=0)


class StockAdjustmentCreate(BaseModel):
    ingredient_id: uuid.UUID
    quantity_delta: Decimal
    movement_type: str = Field(default="adjustment", pattern="^(adjustment|purchase|opening)$")
    notes: Optional[str] = None


class WastageCreate(BaseModel):
    ingredient_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=2, max_length=200)


class RecipeItemIn(BaseModel):
    ingredient_id: uuid.UUID
    quantity_required: Decimal = Field(..., gt=0)


class RecipeCreate(BaseModel):
    menu_item_id: uuid.UUID
    notes: Optional[str] = None
    ingredients: List[RecipeItemIn]


class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    gstin: Optional[str] = None


class POItemIn(BaseModel):
    ingredient_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    unit_cost: Decimal = Field(..., ge=0)


class POCreate(BaseModel):
    branch_id: uuid.UUID
    supplier_id: uuid.UUID
    items: List[POItemIn]


@router.get("/inventory/ingredients")
async def list_ingredients(
    branch_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Ingredient).where(Ingredient.tenant_id == ctx.tenant_id)
    if branch_id:
        ctx.check_branch_access(branch_id)
        q = q.where(Ingredient.branch_id == branch_id)
    rows = (await db.execute(q.order_by(Ingredient.name))).scalars().all()
    return [
        {
            "id": str(i.id),
            "branch_id": str(i.branch_id),
            "name": i.name,
            "category": i.category,
            "unit": i.unit,
            "current_stock": float(i.current_stock),
            "reorder_level": float(i.reorder_level),
            "cost_per_unit": float(i.cost_per_unit),
            "is_low_stock": i.current_stock <= i.reorder_level,
        }
        for i in rows
    ]


@router.post("/inventory/ingredients", status_code=201)
async def create_ingredient(
    payload: IngredientCreate,
    ctx: TenantContext = Depends(require_permission("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    ctx.check_branch_access(payload.branch_id)
    ing = Ingredient(
        tenant_id=ctx.tenant_id,
        branch_id=payload.branch_id,
        name=payload.name,
        category=payload.category,
        unit=payload.unit,
        current_stock=payload.opening_stock,
        reorder_level=payload.reorder_level,
        cost_per_unit=payload.cost_per_unit,
    )
    db.add(ing)
    await db.flush()
    if payload.opening_stock > 0:
        db.add(
            StockMovement(
                tenant_id=ctx.tenant_id,
                branch_id=payload.branch_id,
                ingredient_id=ing.id,
                movement_type="opening",
                quantity_delta=payload.opening_stock,
                unit_cost=payload.cost_per_unit,
                notes="Opening stock",
                created_by_user_id=ctx.user.id,
            )
        )
    await db.commit()
    return {"id": str(ing.id), "name": ing.name, "current_stock": float(ing.current_stock)}


@router.post("/inventory/adjustments", status_code=201)
async def adjust_stock(
    payload: StockAdjustmentCreate,
    ctx: TenantContext = Depends(require_permission("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    ing = (
        await db.execute(
            select(Ingredient).where(
                Ingredient.id == payload.ingredient_id, Ingredient.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    ing.current_stock = Decimal(ing.current_stock) + payload.quantity_delta
    db.add(
        StockMovement(
            tenant_id=ctx.tenant_id,
            branch_id=ing.branch_id,
            ingredient_id=ing.id,
            movement_type=payload.movement_type,
            quantity_delta=payload.quantity_delta,
            unit_cost=ing.cost_per_unit,
            notes=payload.notes,
            created_by_user_id=ctx.user.id,
        )
    )
    await db.commit()
    return {"ingredient_id": str(ing.id), "current_stock": float(ing.current_stock)}


@router.post("/inventory/wastage", status_code=201)
async def record_wastage(
    payload: WastageCreate,
    ctx: TenantContext = Depends(require_permission("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    ing = (
        await db.execute(
            select(Ingredient).where(
                Ingredient.id == payload.ingredient_id, Ingredient.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    ing.current_stock = Decimal(ing.current_stock) - payload.quantity
    loss = (payload.quantity * Decimal(ing.cost_per_unit)).quantize(Decimal("0.01"))
    wr = WastageRecord(
        tenant_id=ctx.tenant_id,
        branch_id=ing.branch_id,
        ingredient_id=ing.id,
        quantity=payload.quantity,
        reason=payload.reason,
        cost_loss=loss,
        recorded_by_user_id=ctx.user.id,
    )
    db.add(wr)
    db.add(
        StockMovement(
            tenant_id=ctx.tenant_id,
            branch_id=ing.branch_id,
            ingredient_id=ing.id,
            movement_type="wastage",
            quantity_delta=-payload.quantity,
            unit_cost=ing.cost_per_unit,
            notes=payload.reason,
            created_by_user_id=ctx.user.id,
        )
    )
    await db.commit()
    return {"id": str(wr.id), "cost_loss": float(loss), "current_stock": float(ing.current_stock)}


@router.get("/recipes")
async def list_recipes(
    ctx: TenantContext = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    recipes = (await db.execute(select(Recipe).where(Recipe.tenant_id == ctx.tenant_id))).scalars().all()
    res = []
    for r in recipes:
        ings = (
            await db.execute(
                select(RecipeIngredient, Ingredient)
                .join(Ingredient, Ingredient.id == RecipeIngredient.ingredient_id)
                .where(RecipeIngredient.recipe_id == r.id)
            )
        ).all()
        res.append(
            {
                "id": str(r.id),
                "menu_item_id": str(r.menu_item_id),
                "ingredients": [
                    {
                        "ingredient_id": str(ing.id),
                        "name": ing.name,
                        "unit": ing.unit,
                        "quantity_required": float(ri.quantity_required),
                    }
                    for ri, ing in ings
                ],
            }
        )
    return res


@router.post("/recipes", status_code=201)
async def create_recipe(
    payload: RecipeCreate,
    ctx: TenantContext = Depends(require_permission("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    recipe = Recipe(tenant_id=ctx.tenant_id, menu_item_id=payload.menu_item_id, notes=payload.notes)
    db.add(recipe)
    await db.flush()
    for item in payload.ingredients:
        db.add(
            RecipeIngredient(
                tenant_id=ctx.tenant_id,
                recipe_id=recipe.id,
                ingredient_id=item.ingredient_id,
                quantity_required=item.quantity_required,
            )
        )
    await db.commit()
    return {"id": str(recipe.id), "menu_item_id": str(recipe.menu_item_id)}


@router.get("/suppliers")
async def list_suppliers(
    ctx: TenantContext = Depends(require_permission("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Supplier).where(Supplier.tenant_id == ctx.tenant_id))).scalars().all()
    return [{"id": str(s.id), "name": s.name, "phone": s.phone, "gstin": s.gstin} for s in rows]


@router.post("/suppliers", status_code=201)
async def create_supplier(
    payload: SupplierCreate,
    ctx: TenantContext = Depends(require_permission("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    s = Supplier(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(s)
    await db.commit()
    return {"id": str(s.id), "name": s.name}


@router.post("/purchase-orders", status_code=201)
async def create_purchase_order(
    payload: POCreate,
    ctx: TenantContext = Depends(require_permission("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    ctx.check_branch_access(payload.branch_id)
    total = sum((i.quantity * i.unit_cost for i in payload.items), Decimal("0.00")).quantize(Decimal("0.01"))
    po = PurchaseOrder(
        tenant_id=ctx.tenant_id,
        branch_id=payload.branch_id,
        supplier_id=payload.supplier_id,
        po_number=f"PO-{secrets.token_hex(3).upper()}",
        status="ordered",
        total_amount=total,
    )
    db.add(po)
    await db.flush()
    for item in payload.items:
        db.add(
            PurchaseOrderItem(
                tenant_id=ctx.tenant_id,
                purchase_order_id=po.id,
                ingredient_id=item.ingredient_id,
                quantity=item.quantity,
                unit_cost=item.unit_cost,
            )
        )
    await db.commit()
    return {"id": str(po.id), "po_number": po.po_number, "total_amount": float(po.total_amount)}


@router.post("/purchase-orders/{po_id}/receive")
async def receive_purchase_order(
    po_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    po = (
        await db.execute(
            select(PurchaseOrder).where(
                PurchaseOrder.id == po_id, PurchaseOrder.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not po or po.status == "received":
        raise HTTPException(status_code=400, detail="PO not found or already received")

    po.status = "received"
    po.received_at = utcnow()
    db.add(
        GoodsReceipt(
            tenant_id=ctx.tenant_id,
            branch_id=po.branch_id,
            purchase_order_id=po.id,
            received_by_user_id=ctx.user.id,
        )
    )
    po_items = (
        await db.execute(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == po.id))
    ).scalars().all()
    for poi in po_items:
        poi.received_quantity = poi.quantity
        ing = (await db.execute(select(Ingredient).where(Ingredient.id == poi.ingredient_id))).scalar_one()
        ing.current_stock = Decimal(ing.current_stock) + Decimal(poi.quantity)
        ing.cost_per_unit = poi.unit_cost
        db.add(
            StockMovement(
                tenant_id=ctx.tenant_id,
                branch_id=po.branch_id,
                ingredient_id=ing.id,
                movement_type="purchase",
                quantity_delta=poi.quantity,
                unit_cost=poi.unit_cost,
                reference_type="purchase_order",
                reference_id=str(po.id),
                notes=f"Received {po.po_number}",
                created_by_user_id=ctx.user.id,
            )
        )
    await db.commit()
    return {"po_id": str(po.id), "status": "received"}

