"""Authenticated tenant context and branch-level access dependencies."""
import uuid
from dataclasses import dataclass
from typing import List, Optional, Set

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, set_rls_tenant_context
from app.core.security import decode_token
from app.modules.roles.models import Permission, Role, RolePermission, UserBranchAccess, UserRole
from app.modules.tenants.models import Tenant
from app.modules.users.models import User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class TenantContext:
    user: User
    tenant_id: Optional[uuid.UUID]
    tenant: Optional[Tenant]
    is_super_admin: bool
    roles: Set[str]
    permissions: Set[str]
    allowed_branch_ids: Optional[Set[uuid.UUID]]  # None means all branches in tenant (owner/admin)

    def has_permission(self, perm: str) -> bool:
        if self.is_super_admin or "owner" in self.roles:
            return True
        return perm in self.permissions

    def check_branch_access(self, branch_id: uuid.UUID) -> None:
        if self.is_super_admin or self.allowed_branch_ids is None:
            return
        if branch_id not in self.allowed_branch_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied for this branch",
            )


async def get_current_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )

    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user ID")

    user = (await db.execute(select(User).where(User.id == user_uuid))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or not found")

    tenant: Optional[Tenant] = None
    if user.tenant_id is not None:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))).scalar_one_or_none()
        if not tenant:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tenant not found")
        if tenant.status == "suspended" and not user.is_super_admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Restaurant account is suspended")
        await set_rls_tenant_context(db, user.tenant_id)

    # Load roles and permissions
    role_rows = (
        await db.execute(
            select(Role.id, Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
        )
    ).all()
    role_ids = [r[0] for r in role_rows]
    role_codes = {r[1] for r in role_rows}

    permissions: Set[str] = set()
    if role_ids:
        perm_rows = (
            await db.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id.in_(role_ids))
            )
        ).scalars().all()
        permissions = set(perm_rows)

    allowed_branch_ids: Optional[Set[uuid.UUID]] = None
    if not user.is_super_admin and "owner" not in role_codes and "tenant_admin" not in role_codes:
        branch_rows = (
            await db.execute(
                select(UserBranchAccess.branch_id).where(UserBranchAccess.user_id == user.id)
            )
        ).scalars().all()
        allowed_branch_ids = set(branch_rows)

    return TenantContext(
        user=user,
        tenant_id=user.tenant_id,
        tenant=tenant,
        is_super_admin=user.is_super_admin,
        roles=role_codes,
        permissions=permissions,
        allowed_branch_ids=allowed_branch_ids,
    )


def require_tenant_context(ctx: TenantContext = Depends(get_current_context)) -> TenantContext:
    if ctx.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant context required",
        )
    return ctx


def require_super_admin(ctx: TenantContext = Depends(get_current_context)) -> TenantContext:
    if not ctx.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin privileges required",
        )
    return ctx

