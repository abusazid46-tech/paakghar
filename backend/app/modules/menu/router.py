"""Menu management and public restaurant menu APIs."""
import os
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.tenant_context import TenantContext
from app.modules.menu.models import (
    MenuCategory,
    MenuItem,
    MenuItemModifierGroup,
    MenuVariant,
    Modifier,
    ModifierGroup,
)
from app.modules.tenants.models import Tenant

router = APIRouter(tags=["Menu"])


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    name_assamese: Optional[str] = None
    sort_order: int = 0


class MenuItemCreate(BaseModel):
    category_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=150)
    name_assamese: Optional[str] = None
    description: Optional[str] = None
    dietary_type: str = Field(default="veg", pattern="^(veg|non_veg|egg)$")
    base_price: Decimal = Field(..., ge=0)
    tax_rate: Decimal = Field(default=Decimal("5.00"), ge=0, le=28)
    kitchen_station_id: Optional[uuid.UUID] = None
    image_url: Optional[str] = None


class MenuItemUpdate(BaseModel):
    category_id: Optional[uuid.UUID] = None
    name: Optional[str] = None
    name_assamese: Optional[str] = None
    description: Optional[str] = None
    dietary_type: Optional[str] = Field(default=None, pattern="^(veg|non_veg|egg)$")
    base_price: Optional[Decimal] = None
    is_available: Optional[bool] = None
    kitchen_station_id: Optional[uuid.UUID] = None
    image_url: Optional[str] = None


class VariantCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    price_delta: Decimal = Field(default=Decimal("0.00"))


class ModifierGroupCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    min_select: int = 0
    max_select: int = 5
    is_required: bool = False


class ModifierCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    price: Decimal = Field(default=Decimal("0.00"), ge=0)


@router.get("/menu/categories")
async def list_categories(
    ctx: TenantContext = Depends(require_permission("menu:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(MenuCategory)
            .where(MenuCategory.tenant_id == ctx.tenant_id, MenuCategory.is_active.is_(True))
            .order_by(MenuCategory.sort_order, MenuCategory.name)
        )
    ).scalars().all()
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "name_assamese": c.name_assamese,
            "sort_order": c.sort_order,
        }
        for c in rows
    ]


@router.post("/menu/categories", status_code=201)
async def create_category(
    payload: CategoryCreate,
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    cat = MenuCategory(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return {"id": str(cat.id), "name": cat.name, "name_assamese": cat.name_assamese}


@router.get("/menu/items")
async def list_menu_items(
    category_id: Optional[uuid.UUID] = Query(default=None),
    ctx: TenantContext = Depends(require_permission("menu:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(MenuItem).where(MenuItem.tenant_id == ctx.tenant_id)
    if category_id:
        q = q.where(MenuItem.category_id == category_id)
    items = (await db.execute(q.order_by(MenuItem.sort_order, MenuItem.name))).scalars().all()
    result = []
    for item in items:
        variants = (
            await db.execute(select(MenuVariant).where(MenuVariant.menu_item_id == item.id))
        ).scalars().all()
        result.append(
            {
                "id": str(item.id),
                "category_id": str(item.category_id),
                "name": item.name,
                "name_assamese": item.name_assamese,
                "description": item.description,
                "dietary_type": item.dietary_type,
                "base_price": float(item.base_price),
                "tax_rate": float(item.tax_rate),
                "kitchen_station_id": str(item.kitchen_station_id) if item.kitchen_station_id else None,
                "image_url": item.image_url,
                "is_available": item.is_available,
                "variants": [
                    {"id": str(v.id), "name": v.name, "price_delta": float(v.price_delta)}
                    for v in variants
                ],
            }
        )
    return result


@router.post("/menu/items", status_code=201)
async def create_menu_item(
    payload: MenuItemCreate,
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    cat = (
        await db.execute(
            select(MenuCategory).where(
                MenuCategory.id == payload.category_id, MenuCategory.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")

    item = MenuItem(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return {
        "id": str(item.id),
        "name": item.name,
        "base_price": float(item.base_price),
        "dietary_type": item.dietary_type,
    }


@router.patch("/menu/items/{item_id}")
async def update_menu_item(
    item_id: uuid.UUID,
    payload: MenuItemUpdate,
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(MenuItem).where(MenuItem.id == item_id, MenuItem.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(item, k, v)
    await db.commit()
    return {"id": str(item.id), "name": item.name, "is_available": item.is_available, "image_url": item.image_url}


@router.delete("/menu/items/{item_id}")
async def delete_menu_item(
    item_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(MenuItem).where(MenuItem.id == item_id, MenuItem.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    try:
        await db.delete(item)
        await db.commit()
        return {"status": "deleted", "id": str(item_id)}
    except Exception:
        await db.rollback()
        item.is_available = False
        await db.commit()
        return {"status": "archived", "id": str(item_id)}


@router.post("/menu/items/{item_id}/image")
async def upload_menu_item_image(
    item_id: uuid.UUID,
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(MenuItem).where(MenuItem.id == item_id, MenuItem.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")

    allowed = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
    if file.content_type not in allowed:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, and WebP images are supported")

    data = await file.read()
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image size must be <= 2 MB")

    ext = allowed[file.content_type]
    rel_dir = os.path.join("uploads", str(ctx.tenant_id), "menu")
    os.makedirs(rel_dir, exist_ok=True)
    filename = f"{item.id}.{ext}"
    filepath = os.path.join(rel_dir, filename)
    with open(filepath, "wb") as f:
        f.write(data)

    item.image_url = f"/uploads/{ctx.tenant_id}/menu/{filename}"
    await db.commit()
    return {"id": str(item.id), "image_url": item.image_url}


@router.post("/menu/items/{item_id}/variants", status_code=201)
async def add_variant(
    item_id: uuid.UUID,
    payload: VariantCreate,
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    item = (
        await db.execute(
            select(MenuItem).where(MenuItem.id == item_id, MenuItem.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    v = MenuVariant(tenant_id=ctx.tenant_id, menu_item_id=item.id, **payload.model_dump())
    db.add(v)
    await db.commit()
    return {"id": str(v.id), "name": v.name, "price_delta": float(v.price_delta)}


@router.post("/menu/modifier-groups", status_code=201)
async def create_modifier_group(
    payload: ModifierGroupCreate,
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    mg = ModifierGroup(tenant_id=ctx.tenant_id, **payload.model_dump())
    db.add(mg)
    await db.commit()
    return {"id": str(mg.id), "name": mg.name}


@router.post("/menu/modifier-groups/{group_id}/modifiers", status_code=201)
async def add_modifier(
    group_id: uuid.UUID,
    payload: ModifierCreate,
    ctx: TenantContext = Depends(require_permission("menu:write")),
    db: AsyncSession = Depends(get_db),
):
    mg = (
        await db.execute(
            select(ModifierGroup).where(ModifierGroup.id == group_id, ModifierGroup.tenant_id == ctx.tenant_id)
        )
    ).scalar_one_or_none()
    if not mg:
        raise HTTPException(status_code=404, detail="Modifier group not found")
    mod = Modifier(tenant_id=ctx.tenant_id, group_id=mg.id, **payload.model_dump())
    db.add(mod)
    await db.commit()
    return {"id": str(mod.id), "name": mod.name, "price": float(mod.price)}


@router.get("/public/menu/{slug}")
async def get_public_menu(slug: str, db: AsyncSession = Depends(get_db)):
    tenant = (await db.execute(select(Tenant).where(Tenant.slug == slug))).scalar_one_or_none()
    if not tenant or tenant.status == "suspended":
        raise HTTPException(status_code=404, detail="Restaurant menu not found")

    categories = (
        await db.execute(
            select(MenuCategory)
            .where(MenuCategory.tenant_id == tenant.id, MenuCategory.is_active.is_(True))
            .order_by(MenuCategory.sort_order, MenuCategory.name)
        )
    ).scalars().all()
    items = (
        await db.execute(
            select(MenuItem)
            .where(MenuItem.tenant_id == tenant.id, MenuItem.is_available.is_(True))
            .order_by(MenuItem.sort_order, MenuItem.name)
        )
    ).scalars().all()

    items_by_cat = {}
    for item in items:
        variants = (
            await db.execute(
                select(MenuVariant).where(
                    MenuVariant.menu_item_id == item.id, MenuVariant.is_available.is_(True)
                )
            )
        ).scalars().all()
        items_by_cat.setdefault(str(item.category_id), []).append(
            {
                "id": str(item.id),
                "name": item.name,
                "name_assamese": item.name_assamese,
                "description": item.description,
                "dietary_type": item.dietary_type,
                "base_price": float(item.base_price),
                "image_url": item.image_url,
                "variants": [
                    {"id": str(v.id), "name": v.name, "price_delta": float(v.price_delta)}
                    for v in variants
                ],
            }
        )

    return {
        "restaurant": {
            "name": tenant.name,
            "slug": tenant.slug,
            "brand_name_assamese": tenant.brand_name_assamese,
            "primary_color": tenant.primary_color,
        },
        "categories": [
            {
                "id": str(c.id),
                "name": c.name,
                "name_assamese": c.name_assamese,
                "items": items_by_cat.get(str(c.id), []),
            }
            for c in categories
        ],
    }

