"""Any successful write must invalidate the org home cache keys."""
from __future__ import annotations

import uuid

import pytest

from app.cache import HomeCache, page_key, version_key
from app.services import home_layout as svc
from conftest import FakeCache, make_tenant


def test_version_key_format():
    org, site = uuid.uuid4(), uuid.uuid4()
    assert version_key(org, site) == f"mini:homever:{org}:{site}"
    assert page_key(org, site, 3) == f"mini:home:{org}:{site}:v3"


def test_invalidate_bumps_version_and_deletes(fake_cache):
    org, site = uuid.uuid4(), uuid.uuid4()
    # Pre-seed a stale page snapshot key.
    fake_cache.store[f"mini:home:{org}:{site}:v1"] = "snapshot"
    fake_cache.store[f"mini:homever:{org}:{site}"] = "1"
    cache = HomeCache(fake_cache)
    result = cache.invalidate(org, site)
    assert result.version == 1
    assert f"mini:home:{org}:{site}:v1" in result.deleted_keys
    assert f"mini:home:{org}:{site}:v1" not in fake_cache.store


def test_any_write_invalidates_home_cache(client, fake_cache, tenant_ids):
    hdr = {"X-Org-Id": str(tenant_ids["org"]), "X-Site-Id": str(tenant_ids["site"])}
    org, site = tenant_ids["org"], tenant_ids["site"]
    # Seed a stale snapshot that a write must blow away.
    fake_cache.store[f"mini:home:{org}:{site}:v0"] = "snapshot"

    # create
    r = client.post("/api/admin/mini-home/entries", headers=hdr, json={
        "title": "大厅", "icon_file_id": "i", "target_path": "pkg-resource/hall/index",
        "sort": 0, "visible_to": "all", "enabled": True,
    })
    assert r.status_code == 201, r.text
    entry_id = r.json()["id"]
    assert f"mini:home:{org}:{site}:v0" in fake_cache.deleted

    # update
    r = client.patch(f"/api/admin/mini-home/entries/{entry_id}", headers=hdr,
                     json={"title": "大会"})
    assert r.status_code == 200, r.text
    assert fake_cache.versions[f"mini:homever:{org}:{site}"] >= 2

    # reorder (need a second entry first)
    r2 = client.post("/api/admin/mini-home/entries", headers=hdr, json={
        "title": "地图", "icon_file_id": "i2", "target_path": "pkg-resource/map/index",
        "sort": 1, "visible_to": "all", "enabled": True,
    })
    second = r2.json()["id"]
    r = client.put("/api/admin/mini-home/entries/sort", headers=hdr,
                   json={"ids": [second, entry_id]})
    assert r.status_code == 200, r.text
    assert [row["id"] for row in r.json()] == [second, entry_id]

    # delete
    r = client.delete(f"/api/admin/mini-home/entries/{entry_id}", headers=hdr)
    assert r.status_code == 204, r.text

    # Every write bumped the version counter past the initial 0.
    assert fake_cache.versions[f"mini:homever:{org}:{site}"] >= 4


class RacingCache(FakeCache):
    """Fake client whose first scan is interrupted by a concurrent writer."""

    def __init__(self, counter: str, late_key: str) -> None:
        super().__init__()
        self.counter = counter
        self.late_key = late_key
        self.injected = False

    def scan_iter(self, match: str | None = None):
        yield from super().scan_iter(match)
        if not self.injected:
            # A writer lands a key (and bumps the version) mid-scan.
            self.injected = True
            self.incr(self.counter)
            self.store[self.late_key] = "snapshot"


def test_invalidation_retries_when_a_write_lands_mid_scan():
    org, site = uuid.uuid4(), uuid.uuid4()
    counter = version_key(org, site)
    stale = f"mini:home:{org}:{site}:v1"
    late = f"mini:home:{org}:{site}:v2"
    racing = RacingCache(counter, late)
    racing.store[stale] = "snapshot"

    result = HomeCache(racing).invalidate(org, site)

    assert result.rounds >= 2
    assert stale in result.deleted_keys
    assert late not in racing.store
    assert racing.versions[counter] == result.version + 1
