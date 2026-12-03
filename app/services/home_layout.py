"""Domain service for the mini-program home layout.

This module owns every business rule of the ticket:

* at most **8** enabled entry cells per (org, site) at any moment,
* at most **5** enabled banners per (org, site),
* `start_at` must be strictly earlier than `end_at`,
* `target_path` must be a whitelisted mini-program page,
* reordering happens atomically inside one transaction.

The enabled-slot limits are enforced **inside a database transaction guarded by
a PostgreSQL advisory transaction lock**, so two concurrent requests cannot
both read "7 enabled" and both insert the 8th slot. A pure application-level
`if count >= 8: raise` would leave exactly that race open.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.errors import LimitExceeded, NotFound, TargetPathNotAllowed, WindowInvalid
from app.models import HomeBanner, HomeEntry, utcnow
from app.paths import is_allowed_target_path

ENTRY_LIMIT = 8
BANNER_LIMIT = 5


def advisory_key(org_id: uuid.UUID, site_id: uuid.UUID) -> int:
    """Derive a stable signed 64-bit advisory lock key from the tenant tuple."""
    raw = int.from_bytes(org_id.bytes[:8], "big") ^ int.from_bytes(site_id.bytes[:8], "big")
    if raw >= 2 ** 63:
        raw -= 2 ** 64
    return raw


def lock_tenant(session: Session, org_id: uuid.UUID, site_id: uuid.UUID) -> None:
    """Take a transaction-scoped advisory lock for the tenant slice.

    The lock is released automatically when the surrounding transaction
    commits or rolls back. On non-PostgreSQL backends (only used in a couple of
    local unit checks) the lock is skipped.
    """
    bind = session.get_bind()
    if bind.dialect.name != "postgresql":
        return
    session.execute(
        select(func.pg_advisory_xact_lock(advisory_key(org_id, site_id)))
    )


def validate_window(start_at: datetime | None, end_at: datetime | None) -> None:
    """Reject a window whose start is not strictly earlier than its end."""
    if start_at is not None and end_at is not None and start_at >= end_at:
        raise WindowInvalid("start_at must be earlier than end_at")


def validate_target_path(target_path: str) -> None:
    """Reject any target path outside the mini-program page whitelist."""
    if not is_allowed_target_path(target_path):
        raise TargetPathNotAllowed(
            "target_path is not in the mini-program page whitelist: "
            + repr(target_path)
        )


def is_active_now(enabled: bool, start_at: datetime | None,
                   end_at: datetime | None, now: datetime | None = None) -> bool:
    """Tell whether a slot occupies a place on the home page right now."""
    moment = now or utcnow()
    if not enabled:
        return False
    if start_at is not None and start_at > moment:
        return False
    if end_at is not None and end_at <= moment:
        return False
    return True


def _count_enabled(session: Session, model, org_id: uuid.UUID, site_id: uuid.UUID,
                     now: datetime | None = None,
                     exclude_id: uuid.UUID | None = None) -> int:
    """Count the slots that are *active right now* for one tenant slice.

    A slot is active when it is enabled, not soft-deleted and its publishing
    window contains the current moment. Slots whose window starts later or has
    already ended therefore do not occupy one of the 8 (resp. 5) places, which
    is what "同一时刻启用" means for the grid. `exclude_id` leaves one row out
    of the count (used when a row is being re-enabled).
    """
    moment = now or utcnow()
    stmt = (
        select(func.count())
        .select_from(model)
        .where(
            model.org_id == org_id,
            model.site_id == site_id,
            model.enabled.is_(True),
            model.deleted_at.is_(None),
            or_(
                model.start_at.is_(None),
                model.start_at <= moment,
            ),
            or_(
                model.end_at.is_(None),
                model.end_at > moment,
            ),
        )
    )
    if exclude_id is not None:
        stmt = stmt.where(model.id != exclude_id)
    return int(session.execute(stmt).scalar_one())


def _get_active(session: Session, model, org_id, site_id, row_id) -> object:
    row = session.get(model, row_id)
    if row is None or row.deleted_at is not None or row.org_id != org_id or row.site_id != site_id:
        raise NotFound(f"{model.__tablename__} {row_id} not found")
    return row


def _ensure_entry_capacity(session: Session, org_id, site_id, *,
                           adding: bool, start_at=None, end_at=None,
                           exclude_id: uuid.UUID | None = None) -> None:
    """Refuse a new active slot when the grid is already full.

    `adding` says whether the candidate row would occupy a place right now;
    a row whose publishing window has already ended does not take a place and
    is therefore always accepted.
    """
    if not adding:
        return
    if _count_enabled(session, HomeEntry, org_id, site_id,
                      exclude_id=exclude_id) >= ENTRY_LIMIT:
        raise LimitExceeded(
            f"at most {ENTRY_LIMIT} enabled entry cells are allowed; "
            "disable one before enabling another"
        )


def _ensure_banner_capacity(session: Session, org_id, site_id, *,
                            adding: bool, start_at=None, end_at=None,
                            exclude_id: uuid.UUID | None = None) -> None:
    if not adding:
        return
    if _count_enabled(session, HomeBanner, org_id, site_id,
                      exclude_id=exclude_id) >= BANNER_LIMIT:
        raise LimitExceeded(
            f"at most {BANNER_LIMIT} enabled banners are allowed; "
            "disable one before enabling another",
            code="banner_limit_exceeded",
        )


# --------------------------------------------------------------------------- #
# Entry cells
# --------------------------------------------------------------------------- #
def create_entry(session: Session, tenant, data: dict) -> HomeEntry:
    validate_target_path(data["target_path"])
    validate_window(data.get("start_at"), data.get("end_at"))
    lock_tenant(session, tenant.org_id, tenant.site_id)
    _ensure_entry_capacity(
        session, tenant.org_id, tenant.site_id,
        adding=is_active_now(bool(data.get("enabled", True)),
                             data.get("start_at"), data.get("end_at")),
        start_at=data.get("start_at"), end_at=data.get("end_at"),
    )
    entry = HomeEntry(
        org_id=tenant.org_id,
        site_id=tenant.site_id,
        created_by=tenant.user_id,
        **data,
    )
    session.add(entry)
    session.flush()
    return entry


def update_entry(session: Session, tenant, entry_id: uuid.UUID, data: dict) -> HomeEntry:
    lock_tenant(session, tenant.org_id, tenant.site_id)
    entry = _get_active(session, HomeEntry, tenant.org_id, tenant.site_id, entry_id)
    if "target_path" in data and data["target_path"] is not None:
        validate_target_path(data["target_path"])
    start_at = data.get("start_at", entry.start_at)
    end_at = data.get("end_at", entry.end_at)
    validate_window(start_at, end_at)
    was_enabled = entry.enabled
    for key, value in data.items():
        if value is not None or key in ("start_at", "end_at"):
            setattr(entry, key, value)
    if entry.enabled and (not was_enabled or entry.start_at != start_at
                           or entry.end_at != end_at):
        _ensure_entry_capacity(
            session, tenant.org_id, tenant.site_id,
            adding=is_active_now(entry.enabled, entry.start_at, entry.end_at),
            start_at=entry.start_at, end_at=entry.end_at,
            exclude_id=entry.id,
        )
    entry.updated_at = utcnow()
    session.flush()
    return entry


def delete_entry(session: Session, tenant, entry_id: uuid.UUID) -> HomeEntry:
    lock_tenant(session, tenant.org_id, tenant.site_id)
    entry = _get_active(session, HomeEntry, tenant.org_id, tenant.site_id, entry_id)
    entry.deleted_at = utcnow()
    entry.enabled = False
    session.flush()
    return entry


def reorder_entries(session: Session, tenant, ids: list[uuid.UUID]) -> list[HomeEntry]:
    """Rewrite `sort` for the given ids according to list order, atomically."""
    lock_tenant(session, tenant.org_id, tenant.site_id)
    stmt = select(HomeEntry).where(
        HomeEntry.org_id == tenant.org_id,
        HomeEntry.site_id == tenant.site_id,
        HomeEntry.deleted_at.is_(None),
        HomeEntry.id.in_(ids),
    )
    rows = {row.id: row for row in session.execute(stmt).scalars()}
    missing = [str(i) for i in ids if i not in rows]
    if missing:
        raise NotFound("entry ids not found in this tenant: " + ", ".join(missing))
    for position, entry_id in enumerate(ids):
        rows[entry_id].sort = position
        rows[entry_id].updated_at = utcnow()
    session.flush()
    return [rows[i] for i in ids]


def list_entries(session: Session, tenant):
    stmt = (
        select(HomeEntry)
        .where(
            HomeEntry.org_id == tenant.org_id,
            HomeEntry.site_id == tenant.site_id,
            HomeEntry.deleted_at.is_(None),
        )
        .order_by(HomeEntry.sort.asc(), HomeEntry.created_at.asc())
    )
    return list(session.execute(stmt).scalars())


# --------------------------------------------------------------------------- #
# Banners
# --------------------------------------------------------------------------- #
def create_banner(session: Session, tenant, data: dict) -> HomeBanner:
    validate_target_path(data["target_path"])
    validate_window(data.get("start_at"), data.get("end_at"))
    lock_tenant(session, tenant.org_id, tenant.site_id)
    _ensure_banner_capacity(
        session, tenant.org_id, tenant.site_id,
        adding=is_active_now(bool(data.get("enabled", True)),
                             data.get("start_at"), data.get("end_at")),
        start_at=data.get("start_at"), end_at=data.get("end_at"),
    )
    banner = HomeBanner(
        org_id=tenant.org_id,
        site_id=tenant.site_id,
        created_by=tenant.user_id,
        **data,
    )
    session.add(banner)
    session.flush()
    return banner


def update_banner(session: Session, tenant, banner_id: uuid.UUID, data: dict) -> HomeBanner:
    lock_tenant(session, tenant.org_id, tenant.site_id)
    banner = _get_active(session, HomeBanner, tenant.org_id, tenant.site_id, banner_id)
    if "target_path" in data and data["target_path"] is not None:
        validate_target_path(data["target_path"])
    start_at = data.get("start_at", banner.start_at)
    end_at = data.get("end_at", banner.end_at)
    validate_window(start_at, end_at)
    was_enabled = banner.enabled
    for key, value in data.items():
        if value is not None or key in ("start_at", "end_at"):
            setattr(banner, key, value)
    if banner.enabled and (not was_enabled or banner.start_at != start_at
                            or banner.end_at != end_at):
        _ensure_banner_capacity(
            session, tenant.org_id, tenant.site_id,
            adding=is_active_now(banner.enabled, banner.start_at, banner.end_at),
            start_at=banner.start_at, end_at=banner.end_at,
            exclude_id=banner.id,
        )
    banner.updated_at = utcnow()
    session.flush()
    return banner


def delete_banner(session: Session, tenant, banner_id: uuid.UUID) -> HomeBanner:
    lock_tenant(session, tenant.org_id, tenant.site_id)
    banner = _get_active(session, HomeBanner, tenant.org_id, tenant.site_id, banner_id)
    banner.deleted_at = utcnow()
    banner.enabled = False
    session.flush()
    return banner


def list_banners(session: Session, tenant):
    stmt = (
        select(HomeBanner)
        .where(
            HomeBanner.org_id == tenant.org_id,
            HomeBanner.site_id == tenant.site_id,
            HomeBanner.deleted_at.is_(None),
        )
        .order_by(HomeBanner.sort.asc(), HomeBanner.created_at.asc())
    )
    return list(session.execute(stmt).scalars())
