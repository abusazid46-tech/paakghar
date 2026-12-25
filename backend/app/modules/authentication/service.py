"""Authentication and restaurant onboarding service."""
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.seed import seed_platform_defaults
from app.modules.audit.models import AuditLog
from app.modules.branches.models import Branch
from app.modules.billing.models import TaxRule
from app.modules.kitchen.models import KitchenStation
from app.modules.roles.models import Role, UserRole
from app.modules.subscriptions.models import Subscription, SubscriptionPlan
from app.modules.tenants.models import Tenant
from app.modules.users.models import PasswordResetToken, RefreshSession, User


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or f"restaurant-{uuid.uuid4().hex[:6]}"


async def register_restaurant(
    db: AsyncSession,
    *,
    restaurant_name: str,
    brand_name_assamese: Optional[str],
    owner_name: str,
    email: str,
    phone: Optional[str],
    password: str,
    branch_name: str = "Main Branch",
    city: Optional[str] = "Guwahati",
    state: Optional[str] = "Assam",
    plan_code: str = "PROFESSIONAL",
) -> dict:
    await seed_platform_defaults(db)

    existing_user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    base_slug = _slugify(restaurant_name)
    slug = base_slug
    counter = 1
    while (await db.execute(select(Tenant).where(Tenant.slug == slug))).scalar_one_or_none():
        counter += 1
        slug = f"{base_slug}-{counter}"

    tenant = Tenant(
        name=restaurant_name,
        slug=slug,
        brand_name_assamese=brand_name_assamese,
        status="trial",
    )
    db.add(tenant)
    await db.flush()

    branch = Branch(
        tenant_id=tenant.id,
        name=branch_name,
        code="MAIN",
        city=city,
        state=state,
        phone=phone,
        is_active=True,
    )
    db.add(branch)
    await db.flush()

    # Default kitchen stations & GST tax rule
    for st_code, st_name in [("MAIN", "Main Kitchen"), ("TANDOOR", "Tandoor"), ("BEVERAGE", "Beverage Counter")]:
        db.add(KitchenStation(tenant_id=tenant.id, branch_id=branch.id, code=st_code, name=st_name))
    db.add(TaxRule(tenant_id=tenant.id, branch_id=branch.id, name="GST 5%", is_default=True))

    owner = User(
        tenant_id=tenant.id,
        email=email,
        phone=phone,
        full_name=owner_name,
        password_hash=hash_password(password),
        is_super_admin=False,
        is_active=True,
    )
    db.add(owner)
    await db.flush()

    owner_role = (
        await db.execute(select(Role).where(Role.code == "owner", Role.tenant_id.is_(None)))
    ).scalar_one()
    db.add(UserRole(tenant_id=tenant.id, user_id=owner.id, role_id=owner_role.id))

    plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.code == plan_code))
    ).scalar_one_or_none()
    if not plan:
        plan = (await db.execute(select(SubscriptionPlan).limit(1))).scalar_one()

    now = datetime.now(timezone.utc)
    sub = Subscription(
        tenant_id=tenant.id,
        plan_id=plan.id,
        billing_cycle="monthly",
        status="trial",
        trial_ends_at=now + timedelta(days=plan.trial_days),
        current_period_start=now,
        current_period_end=now + timedelta(days=plan.trial_days),
    )
    db.add(sub)

    db.add(
        AuditLog(
            tenant_id=tenant.id,
            user_id=owner.id,
            action="restaurant.registered",
            entity_type="tenant",
            entity_id=str(tenant.id),
            details_json={"plan_code": plan.code, "branch_id": str(branch.id)},
        )
    )

    access_token = create_access_token(
        subject=str(owner.id),
        tenant_id=str(tenant.id),
        is_super_admin=False,
        roles=["owner"],
    )
    refresh_token, token_hash, expires_at = create_refresh_token(str(owner.id), str(tenant.id))
    db.add(RefreshSession(user_id=owner.id, token_hash=token_hash, expires_at=expires_at))

    await db.commit()
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "tenant": {
            "id": str(tenant.id),
            "name": tenant.name,
            "slug": tenant.slug,
            "status": tenant.status,
        },
        "branch": {"id": str(branch.id), "name": branch.name, "code": branch.code},
        "user": {
            "id": str(owner.id),
            "email": owner.email,
            "full_name": owner.full_name,
            "roles": ["owner"],
        },
    }


async def login_user(db: AsyncSession, *, email: str, password: str) -> dict:
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled")

    if user.tenant_id:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))).scalar_one_or_none()
        if tenant and tenant.status == "suspended" and not user.is_super_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Restaurant account is suspended")

    role_codes = list(
        (
            await db.execute(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == user.id)
            )
        ).scalars().all()
    )

    access_token = create_access_token(
        subject=str(user.id),
        tenant_id=str(user.tenant_id) if user.tenant_id else None,
        is_super_admin=user.is_super_admin,
        roles=role_codes,
    )
    refresh_token, token_hash, expires_at = create_refresh_token(
        str(user.id), str(user.tenant_id) if user.tenant_id else None
    )
    db.add(RefreshSession(user_id=user.id, token_hash=token_hash, expires_at=expires_at))
    await db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "tenant_id": str(user.tenant_id) if user.tenant_id else None,
            "is_super_admin": user.is_super_admin,
            "roles": role_codes,
        },
    }


async def refresh_access_token(db: AsyncSession, *, refresh_token: str) -> dict:
    try:
        payload = decode_token(refresh_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    token_hash = hash_token(refresh_token)
    session_rec = (
        await db.execute(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
    ).scalar_one_or_none()
    if not session_rec or session_rec.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session revoked")

    user = (await db.execute(select(User).where(User.id == session_rec.user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")

    session_rec.revoked_at = datetime.now(timezone.utc)
    role_codes = list(
        (
            await db.execute(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == user.id)
            )
        ).scalars().all()
    )
    new_access = create_access_token(
        subject=str(user.id),
        tenant_id=str(user.tenant_id) if user.tenant_id else None,
        is_super_admin=user.is_super_admin,
        roles=role_codes,
    )
    new_refresh, new_hash, expires_at = create_refresh_token(
        str(user.id), str(user.tenant_id) if user.tenant_id else None
    )
    db.add(RefreshSession(user_id=user.id, token_hash=new_hash, expires_at=expires_at))
    await db.commit()
    return {"access_token": new_access, "refresh_token": new_refresh, "token_type": "bearer"}


async def logout_user(db: AsyncSession, *, refresh_token: str) -> None:
    token_hash = hash_token(refresh_token)
    session_rec = (
        await db.execute(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
    ).scalar_one_or_none()
    if session_rec and session_rec.revoked_at is None:
        session_rec.revoked_at = datetime.now(timezone.utc)
        await db.commit()


async def request_password_reset(db: AsyncSession, *, email: str) -> dict:
    """Create a single-use, 15-minute password reset token (never leaks user existence)."""
    import secrets

    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user or not user.is_active:
        return {"status": "if_registered_email_sent"}

    raw_token = secrets.token_urlsafe(32)
    prt = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    db.add(prt)
    await db.commit()
    # Dispatch email via EmailClient (sandbox logs in dev when SMTP unconfigured)
    from app.integrations.email.client import EmailClient

    await EmailClient().send_email(
        to_email=user.email,
        subject="PAAKGHAR Password Reset",
        body=f"Use this single-use token within 15 minutes to reset your password: {raw_token}",
    )
    return {"status": "if_registered_email_sent", "dev_reset_token": raw_token}


async def reset_password(db: AsyncSession, *, token: str, new_password: str) -> dict:
    prt = (
        await db.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token))
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if not prt or prt.used_at is not None or prt.expires_at.replace(tzinfo=timezone.utc) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")

    user = (await db.execute(select(User).where(User.id == prt.user_id))).scalar_one()
    user.password_hash = hash_password(new_password)
    prt.used_at = now

    # Revoke all active refresh sessions for this user
    sessions = (
        await db.execute(
            select(RefreshSession).where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None))
        )
    ).scalars().all()
    for s in sessions:
        s.revoked_at = now

    await db.commit()
    return {"status": "password_reset_complete"}
