"""Admin HTTP routes for the mini-program home layout.

All routes require the `mini_home.manage` permission point and a tenant
(`X-Org-Id` / `X-Site-Id`). Every successful write invalidates the org's
home-page cache keys.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.authz import require_mini_home_manage
from app.deps import get_cache, get_session
from app.identity import Tenant, get_tenant
from app.schemas import (
    BannerCreate,
    BannerOut,
    BannerUpdate,
    EntryCreate,
    EntryOut,
    EntryUpdate,
    SortRequest,
)
from app.services import home_layout as svc

router = APIRouter(prefix="/api/admin/mini-home", tags=["mini-home-admin"])

_PERM = Depends(require_mini_home_manage)
_DB = Depends(get_session)
_CACHE = Depends(get_cache)


def _invalidate(cache, tenant: Tenant) -> None:
    cache.invalidate(tenant.org_id, tenant.site_id)


# --------------------------------------------------------------------------- #
# Entry cells
# --------------------------------------------------------------------------- #
@router.get("/entries", response_model=list[EntryOut], dependencies=[_PERM])
def list_entries(tenant: Tenant = Depends(get_tenant), db: Session = _DB):
    return svc.list_entries(db, tenant)


@router.post("/entries", response_model=EntryOut, status_code=status.HTTP_201_CREATED,
             dependencies=[_PERM])
def create_entry(payload: EntryCreate, tenant: Tenant = Depends(get_tenant),
                 db: Session = _DB, cache=_CACHE):
    entry = svc.create_entry(db, tenant, payload.model_dump())
    db.commit()
    _invalidate(cache, tenant)
    db.refresh(entry)
    return entry


@router.patch("/entries/{entry_id}", response_model=EntryOut, dependencies=[_PERM])
def update_entry(entry_id: uuid.UUID, payload: EntryUpdate,
                 tenant: Tenant = Depends(get_tenant), db: Session = _DB, cache=_CACHE):
    entry = svc.update_entry(db, tenant, entry_id, payload.model_dump(exclude_unset=True))
    db.commit()
    _invalidate(cache, tenant)
    db.refresh(entry)
    return entry


@router.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[_PERM])
def delete_entry(entry_id: uuid.UUID, tenant: Tenant = Depends(get_tenant),
                 db: Session = _DB, cache=_CACHE):
    svc.delete_entry(db, tenant, entry_id)
    db.commit()
    _invalidate(cache, tenant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/entries/sort", response_model=list[EntryOut], dependencies=[_PERM])
def sort_entries(payload: SortRequest, tenant: Tenant = Depends(get_tenant),
                 db: Session = _DB, cache=_CACHE):
    rows = svc.reorder_entries(db, tenant, payload.ids)
    db.commit()
    _invalidate(cache, tenant)
    for row in rows:
        db.refresh(row)
    return rows


# --------------------------------------------------------------------------- #
# Banners
# --------------------------------------------------------------------------- #
@router.get("/banners", response_model=list[BannerOut], dependencies=[_PERM])
def list_banners(tenant: Tenant = Depends(get_tenant), db: Session = _DB):
    return svc.list_banners(db, tenant)


@router.post("/banners", response_model=BannerOut, status_code=status.HTTP_201_CREATED,
             dependencies=[_PERM])
def create_banner(payload: BannerCreate, tenant: Tenant = Depends(get_tenant),
                  db: Session = _DB, cache=_CACHE):
    banner = svc.create_banner(db, tenant, payload.model_dump())
    db.commit()
    _invalidate(cache, tenant)
    db.refresh(banner)
    return banner


@router.patch("/banners/{banner_id}", response_model=BannerOut, dependencies=[_PERM])
def update_banner(banner_id: uuid.UUID, payload: BannerUpdate,
                  tenant: Tenant = Depends(get_tenant), db: Session = _DB, cache=_CACHE):
    banner = svc.update_banner(db, tenant, banner_id, payload.model_dump(exclude_unset=True))
    db.commit()
    _invalidate(cache, tenant)
    db.refresh(banner)
    return banner


@router.delete("/banners/{banner_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[_PERM])
def delete_banner(banner_id: uuid.UUID, tenant: Tenant = Depends(get_tenant),
                  db: Session = _DB, cache=_CACHE):
    svc.delete_banner(db, tenant, banner_id)
    db.commit()
    _invalidate(cache, tenant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
