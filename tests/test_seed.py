"""Default eight entry cells seed idempotently."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select

from app.models import HomeEntry
from seeds.default_entries import DEFAULT_ENTRIES, seed_default_entries


def test_seed_creates_eight(session):
    org, site = uuid.uuid4(), uuid.uuid4()
    created = seed_default_entries(session, org, site)
    session.commit()
    assert created == 8
    count = session.execute(select(func.count()).select_from(HomeEntry)).scalar_one()
    assert count == 8


def test_seed_is_idempotent(session):
    org, site = uuid.uuid4(), uuid.uuid4()
    seed_default_entries(session, org, site)
    session.commit()
    again = seed_default_entries(session, org, site)
    session.commit()
    assert again == 0


def test_seed_paths_are_whitelisted():
    from app.paths import is_allowed_target_path

    for spec in DEFAULT_ENTRIES:
        assert is_allowed_target_path(spec["target_path"]), spec["target_path"]
