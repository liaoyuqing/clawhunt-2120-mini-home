"""Entry-grid limit: at most 8 enabled cells; the 9th returns 422."""
from __future__ import annotations

import threading
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.errors import LimitExceeded
from app.services import home_layout as svc
from conftest import make_tenant
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker


def _enable_n(session, tenant, n):
    for i in range(n):
        svc.create_entry(session, tenant, {
            "title": "格" + str(i), "icon_file_id": f"i{i}",
            "target_path": "pkg-resource/hall/index", "sort": i,
            "visible_to": "all", "enabled": True,
        })
    session.commit()


def test_eight_enabled_allowed(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    _enable_n(session, tenant, 8)
    rows = svc.list_entries(session, tenant)
    assert len([r for r in rows if r.enabled]) == 8


def test_enabling_the_ninth_entry_is_rejected(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    _enable_n(session, tenant, 8)
    with pytest.raises(LimitExceeded) as ei:
        svc.create_entry(session, tenant, {
            "title": "第九个", "icon_file_id": "i9",
            "target_path": "pkg-resource/hall/index", "sort": 9,
            "visible_to": "all", "enabled": True,
        })
    assert ei.value.status_code == 422
    assert ei.value.code == "entry_limit_exceeded"
    session.rollback()


def test_disabled_entries_do_not_count(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    _enable_n(session, tenant, 7)
    svc.create_entry(session, tenant, {
        "title": "停用格", "icon_file_id": "d", "target_path": "pkg-resource/hall/index",
        "sort": 7, "visible_to": "all", "enabled": False,
    })
    session.commit()
    # 7 enabled + 1 disabled -> enabling one more is fine (becomes 8 enabled)
    svc.create_entry(session, tenant, {
        "title": "第八个", "icon_file_id": "e", "target_path": "pkg-resource/hall/index",
        "sort": 8, "visible_to": "all", "enabled": True,
    })
    session.commit()
    assert len([r for r in svc.list_entries(session, tenant) if r.enabled]) == 8


def test_re_enabling_after_disable_works(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    _enable_n(session, tenant, 8)
    first = svc.list_entries(session, tenant)[0]
    svc.delete_entry(session, tenant, first.id)
    session.commit()
    svc.create_entry(session, tenant, {
        "title": "替补格", "icon_file_id": "r", "target_path": "pkg-resource/hall/index",
        "sort": 9, "visible_to": "all", "enabled": True,
    })
    session.commit()
    assert len([r for r in svc.list_entries(session, tenant) if r.enabled]) == 8


def test_enabling_ninth_via_api_returns_422(client, tenant_ids):
    org, site = str(tenant_ids["org"]), str(tenant_ids["site"])
    hdr = {"X-Org-Id": org, "X-Site-Id": site}
    for i in range(8):
        r = client.post("/api/admin/mini-home/entries", headers=hdr, json={
            "title": "格" + str(i), "icon_file_id": f"i{i}",
            "target_path": "pkg-resource/hall/index", "sort": i,
            "visible_to": "all", "enabled": True,
        })
        assert r.status_code == 201, r.text
    r = client.post("/api/admin/mini-home/entries", headers=hdr, json={
        "title": "第九个", "icon_file_id": "i9",
        "target_path": "pkg-resource/hall/index", "sort": 9,
        "visible_to": "all", "enabled": True,
    })
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "entry_limit_exceeded"


def test_expired_slot_does_not_consume_a_place(session, tenant_ids):
    """A slot whose window already ended is not "enabled right now"."""
    tenant = make_tenant(tenant_ids)
    now = datetime.now(timezone.utc)
    _enable_n(session, tenant, 7)
    svc.create_entry(session, tenant, {
        "title": "过期格", "icon_file_id": "old",
        "target_path": "pkg-resource/hall/index", "sort": 8,
        "visible_to": "all", "enabled": True,
        "start_at": now - timedelta(days=2),
        "end_at": now - timedelta(days=1),
    })
    session.commit()
    # 8 enabled rows exist but only 7 are active right now -> one more fits
    svc.create_entry(session, tenant, {
        "title": "新格", "icon_file_id": "new",
        "target_path": "pkg-resource/hall/index", "sort": 9,
        "visible_to": "all", "enabled": True,
    })
    session.commit()
    active = [
        r for r in svc.list_entries(session, tenant)
        if r.enabled and (r.start_at is None or r.start_at <= now)
        and (r.end_at is None or r.end_at > now)
    ]
    assert len(active) == 8


def test_concurrent_enable_never_exceeds_eight(engine, tenant_ids):
    """Two threads race to enable the 8th slot; only one may win."""
    tenant = make_tenant(tenant_ids)
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)

    setup = factory()
    _enable_n(setup, tenant, 7)
    setup.close()

    barrier = threading.Barrier(2)
    results: list[str] = []

    def worker(tag: str) -> None:
        s = factory()
        try:
            barrier.wait()
            svc.create_entry(s, tenant, {
                "title": "并发" + tag, "icon_file_id": tag,
                "target_path": "pkg-resource/hall/index", "sort": 0,
                "visible_to": "all", "enabled": True,
            })
            s.commit()
            results.append("ok:" + tag)
        except LimitExceeded:
            s.rollback()
            results.append("limit:" + tag)
        except Exception as exc:  # pragma: no cover - diagnostic
            s.rollback()
            results.append("err:" + type(exc).__name__)
        finally:
            s.close()

    threads = [threading.Thread(target=worker, args=(str(i),)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    oks = [r for r in results if r.startswith("ok:")]
    limits = [r for r in results if r.startswith("limit:")]
    assert len(oks) == 1 and len(limits) == 1, results

    check = factory()
    enabled = [r for r in svc.list_entries(check, tenant) if r.enabled]
    assert len(enabled) == 8
    check.close()


def test_advisory_lock_is_released_on_rollback(engine, tenant_ids):
    """pg_advisory_xact_lock is transaction scoped: rollback frees it."""
    key = svc.advisory_key(tenant_ids["org"], tenant_ids["site"])
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)

    holder = factory()
    holder.execute(select(func.pg_advisory_xact_lock(key)))
    probe = factory()
    held = probe.execute(select(func.pg_try_advisory_xact_lock(key))).scalar_one()
    assert held is False
    probe.rollback()
    probe.close()

    holder.rollback()
    holder.close()

    after = factory()
    freed = after.execute(select(func.pg_try_advisory_xact_lock(key))).scalar_one()
    assert freed is True
    after.rollback()
    after.close()
