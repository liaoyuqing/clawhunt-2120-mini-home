"""Banner carousel: at most 5 enabled; window ordering; CRUD."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.errors import LimitExceeded, WindowInvalid
from app.services import home_layout as svc
from conftest import make_tenant


def _banner(i, **over):
    data = {"image_file_id": f"img{i}", "title": f"b{i}",
            "target_path": "pkg-activity/list/index", "sort": i, "enabled": True}
    data.update(over)
    return data


def test_five_enabled_banners_allowed(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    for i in range(5):
        svc.create_banner(session, tenant, _banner(i))
    session.commit()
    assert len([b for b in svc.list_banners(session, tenant) if b.enabled]) == 5


def test_sixth_banner_rejected(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    for i in range(5):
        svc.create_banner(session, tenant, _banner(i))
    session.commit()
    with pytest.raises(LimitExceeded) as ei:
        svc.create_banner(session, tenant, _banner(5))
    assert ei.value.code == "banner_limit_exceeded"
    session.rollback()


def test_banner_window_start_before_end(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    now = datetime.now(timezone.utc)
    with pytest.raises(WindowInvalid):
        svc.create_banner(session, tenant, _banner(0, start_at=now, end_at=now))
    session.rollback()


def test_banner_valid_window_ok(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    now = datetime.now(timezone.utc)
    row = svc.create_banner(session, tenant, _banner(
        0, start_at=now, end_at=now + timedelta(days=1)))
    session.commit()
    assert row.end_at > row.start_at
