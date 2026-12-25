"""Idempotent database bootstrap for permissions, system roles, plans, and super admin."""
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.permissions import DEFAULT_PERMISSIONS, DEFAULT_ROLE_PERMISSIONS
from app.core.security import hash_password
from app.modules.roles.models import Permission, Role, RolePermission
from app.modules.subscriptions.models import FeatureFlag, SubscriptionPlan
from app.modules.users.models import User


async def seed_platform_defaults(db: AsyncSession) -> None:
    """Ensure permissions, system roles, subscription plans, and super admin exist."""
    # 1. Permissions
    existing_perms = {
        p.code: p for p in (await db.execute(select(Permission))).scalars().all()
    }
    for code, module, desc in DEFAULT_PERMISSIONS:
        if code not in existing_perms:
            perm = Permission(code=code, module=module, description=desc)
            db.add(perm)
            await db.flush()
            existing_perms[code] = perm

    # 2. System Roles
    existing_roles = {
        r.code: r
        for r in (await db.execute(select(Role).where(Role.tenant_id.is_(None)))).scalars().all()
    }
    for role_code, perm_codes in DEFAULT_ROLE_PERMISSIONS.items():
        role = existing_roles.get(role_code)
        if not role:
            role = Role(
                tenant_id=None,
                name=role_code.replace("_", " ").title(),
                code=role_code,
                description=f"Default {role_code} role",
                is_system=True,
            )
            db.add(role)
            await db.flush()
            existing_roles[role_code] = role

        existing_rp = set(
            (
                await db.execute(
                    select(RolePermission.permission_id).where(RolePermission.role_id == role.id)
                )
            ).scalars().all()
        )
        for pcode in perm_codes:
            perm = existing_perms.get(pcode)
            if perm and perm.id not in existing_rp:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    # 3. Subscription Plans
    plans_data = [
        {
            "code": "STARTER",
            "name": "Starter",
            "description": "Ideal for cafes, bakeries, and single-outlet restaurants.",
            "price_monthly": Decimal("499.00"),
            "price_yearly": Decimal("4999.00"),
            "max_branches": 1,
            "max_users": 10,
            "max_storage_mb": 500,
            "trial_days": 14,
            "features_json": {"qr_ordering": True, "pos": True, "kds": True, "ai_insights": False},
        },
        {
            "code": "PROFESSIONAL",
            "name": "Professional",
            "description": "Full operations with inventory, recipes, CRM, and multi-branch support.",
            "price_monthly": Decimal("999.00"),
            "price_yearly": Decimal("9999.00"),
            "max_branches": 3,
            "max_users": 35,
            "max_storage_mb": 2048,
            "trial_days": 14,
            "features_json": {"qr_ordering": True, "pos": True, "kds": True, "inventory": True, "crm": True, "ai_insights": True},
        },
        {
            "code": "ENTERPRISE",
            "name": "Enterprise",
            "description": "Unlimited scale for restaurant chains and cloud kitchen groups.",
            "price_monthly": Decimal("2499.00"),
            "price_yearly": Decimal("24999.00"),
            "max_branches": 50,
            "max_users": 500,
            "max_storage_mb": 20480,
            "trial_days": 14,
            "features_json": {"qr_ordering": True, "pos": True, "kds": True, "inventory": True, "crm": True, "ai_insights": True, "api_access": True},
        },
    ]
    for pdata in plans_data:
        existing_plan = (
            await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.code == pdata["code"]))
        ).scalar_one_or_none()
        if not existing_plan:
            db.add(SubscriptionPlan(**pdata))

    # 4. Default Feature Flags
    for key, desc, enabled in [
        ("ai_forecasting", "AI demand & low-stock forecasting", True),
        ("whatsapp_campaigns", "WhatsApp Cloud API marketing campaigns", True),
        ("offline_pos_sync", "Offline POS draft synchronization", True),
    ]:
        ff = (await db.execute(select(FeatureFlag).where(FeatureFlag.key == key))).scalar_one_or_none()
        if not ff:
            db.add(FeatureFlag(key=key, description=desc, default_enabled=enabled))

    # 5. Super Admin
    super_admin = (
        await db.execute(select(User).where(User.email == settings.SUPER_ADMIN_EMAIL))
    ).scalar_one_or_none()
    if not super_admin:
        db.add(
            User(
                tenant_id=None,
                email=settings.SUPER_ADMIN_EMAIL,
                full_name="Jajabor AI Super Admin",
                password_hash=hash_password(settings.SUPER_ADMIN_PASSWORD),
                is_super_admin=True,
                is_active=True,
            )
        )

    await db.commit()

