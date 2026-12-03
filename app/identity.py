"""Tenant identity resolved from required request headers.

Every admin request must carry `X-Org-Id` and `X-Site-Id` (UUID). `X-User-Id`
is optional but recorded as `created_by`. Missing or malformed identifiers are
rejected with HTTP 422 before any handler runs.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Header

from app.errors import ValidationAppError


@dataclass(frozen=True)
class Tenant:
    org_id: uuid.UUID
    site_id: uuid.UUID
    user_id: uuid.UUID | None


def _parse_uuid(value: str, header: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValidationAppError(
            f"header {header} must be a UUID", code="invalid_tenant_header"
        ) from exc


async def get_tenant(
    x_org_id: str | None = Header(default=None),
    x_site_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> Tenant:
    """FastAPI dependency resolving the :class:`Tenant` from headers."""
    if x_org_id is None or not x_org_id.strip():
        raise ValidationAppError("header X-Org-Id is required", code="missing_org_header")
    if x_site_id is None or not x_site_id.strip():
        raise ValidationAppError("header X-Site-Id is required", code="missing_site_header")
    org = _parse_uuid(x_org_id, "X-Org-Id")
    site = _parse_uuid(x_site_id, "X-Site-Id")
    user = None
    if x_user_id is not None and x_user_id.strip():
        user = _parse_uuid(x_user_id, "X-User-Id")
    return Tenant(org_id=org, site_id=site, user_id=user)
