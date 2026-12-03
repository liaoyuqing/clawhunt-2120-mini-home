"""IAM integration seam (interface stub for S2-IAM).

The ticket depends on S2-IAM (identity, roles and data scope), which is
delivered by another work item. Until that service exists, this module exposes
a narrow gateway so the home-layout service can be developed and tested
against a stub. The seam is deliberately small: given the caller tenant and
the raw permission header, return the set of granted permission points.

Integration point (documented in README):
    * production : replace HeaderIamStub with a gateway that calls the
      S2-IAM permission lookup for (org_id, site_id, user_id);
    * the rest of the code base only depends on the IamGateway protocol, so
      no other file has to change.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.identity import Tenant


@runtime_checkable
class IamGateway(Protocol):
    """Gateway returning the permission points granted to the caller."""

    async def permissions_for(self, tenant: Tenant, raw_header: str | None) -> set[str]:
        ...


class HeaderIamStub:
    """Stub gateway reading granted permissions from the X-Permissions header.

    The header carries a comma separated list of permission points, e.g.
    "mini_home.manage,member.view". This is a stand-in for the S2-IAM
    permission lookup and must not be trusted in production; the deployment
    swaps in the real gateway (see app.main).
    """

    HEADER = "X-Permissions"

    async def permissions_for(self, tenant: Tenant, raw_header: str | None) -> set[str]:
        if not raw_header:
            return set()
        return {part.strip() for part in raw_header.split(",") if part.strip()}
