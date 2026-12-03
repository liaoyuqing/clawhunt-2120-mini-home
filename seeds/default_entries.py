"""Default entry-grid seed data (8 cells) for the mini-program home page.

The eight cells mirror the requirement: 资源大厅、资源地图、发布资源、我的发布、
近期活动、学院课程、会员认证、我的资料. Each target path is a whitelisted
mini-program page. The seeder is idempotent per (org, site): running it twice
does not duplicate rows.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import HomeEntry

DEFAULT_ENTRIES: list[dict] = [
    {"title": "资源大厅", "icon_file_id": "icon-resource-hall", "target_path": "pkg-resource/hall/index", "sort": 0, "visible_to": "all"},
    {"title": "资源地图", "icon_file_id": "icon-resource-map", "target_path": "pkg-resource/map/index", "sort": 1, "visible_to": "all"},
    {"title": "发布资源", "icon_file_id": "icon-publish", "target_path": "pkg-resource/publish/index", "sort": 2, "visible_to": "verified"},
    {"title": "我的发布", "icon_file_id": "icon-my-publish", "target_path": "pkg-resource/mine/index", "sort": 3, "visible_to": "verified"},
    {"title": "近期活动", "icon_file_id": "icon-activity", "target_path": "pkg-activity/list/index", "sort": 4, "visible_to": "all"},
    {"title": "学院课程", "icon_file_id": "icon-course", "target_path": "pkg-course/list/index", "sort": 5, "visible_to": "all"},
    {"title": "会员认证", "icon_file_id": "icon-verify", "target_path": "pkg-member/verify/index", "sort": 6, "visible_to": "all"},
    {"title": "我的资料", "icon_file_id": "icon-profile", "target_path": "pkg-member/profile/index", "sort": 7, "visible_to": "all"},
]


def seed_default_entries(session: Session, org_id: uuid.UUID, site_id: uuid.UUID) -> int:
    """Insert the eight default cells when the tenant slice is empty.

    Returns the number of rows created (0 when the slice already has entries).
    """
    existing = session.execute(
        select(HomeEntry.id).where(
            HomeEntry.org_id == org_id,
            HomeEntry.site_id == site_id,
            HomeEntry.deleted_at.is_(None),
        ).limit(1)
    ).first()
    if existing is not None:
        return 0
    for spec in DEFAULT_ENTRIES:
        session.add(
            HomeEntry(org_id=org_id, site_id=site_id, enabled=True, **spec)
        )
    return len(DEFAULT_ENTRIES)
