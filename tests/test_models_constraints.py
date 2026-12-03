"""Database-level constraints on the two tables."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import HomeBanner, HomeEntry

ORG = uuid.uuid4()
SITE = uuid.uuid4()


def _entry(**over):
    base = dict(org_id=ORG, site_id=SITE, title="大厅", icon_file_id="i",
                target_path="pkg-resource/hall/index", sort=0,
                visible_to="all", enabled=True)
    base.update(over)
    return HomeEntry(**base)


def test_entry_title_too_short_rejected(session):
    session.add(_entry(title="A"))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_entry_window_must_be_ordered(session):
    now = datetime.now(timezone.utc)
    session.add(_entry(start_at=now, end_at=now - timedelta(hours=1)))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_banner_window_must_be_ordered(session):
    now = datetime.now(timezone.utc)
    session.add(HomeBanner(org_id=ORG, site_id=SITE, image_file_id="img",
                           title="b", target_path="pkg-activity/list/index",
                           start_at=now, end_at=now))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_audit_columns_populated(session):
    session.add(_entry())
    session.flush()
    row = session.query(HomeEntry).one()
    assert row.id is not None and row.org_id == ORG and row.site_id == SITE
    assert row.created_at is not None and row.updated_at is not None
    assert row.deleted_at is None


def test_visible_to_enum_rejects_unknown(session):
    session.add(_entry(visible_to="staff"))
    with pytest.raises(Exception):
        session.flush()
    session.rollback()
