"""Permission gate for the mini-home admin surface.

The ticket requires the permission point mini_home.manage. Authorization is
delegated to an app.iam.IamGateway; the default implementation is the
header-based interface stub standing in for the S2-IAM service.
"""
from __future__ import annotations

from fastapi import Depends, Header

from app.errors import AppError
from app.iam import HeaderIamStub, IamGateway
from app.identity import Tenant, get_tenant

PERMISSION = "mini_home.manage"

_gateway: IamGateway = HeaderIamStub()


def set_gateway(gateway: IamGateway) -> None:
    """Install the IAM gateway (used by tests and by the real deployment)."""
    global _gateway
    _gateway = gateway


def get_gateway() -> IamGateway:
    return _gateway


class PermissionDenied(AppError):
    status_code = 403
    code = "permission_denied"


async def require_mini_home_manage(
    x_permissions: str | None = Header(default=None),
    tenant: Tenant = Depends(get_tenant),
) -> None:
    """FastAPI dependency enforcing the mini_home.manage permission point."""
    granted = await _gateway.permissions_for(tenant, x_permissions)
    if PERMISSION not in granted:
        raise PermissionDenied(f"permission {PERMISSION} is required")
