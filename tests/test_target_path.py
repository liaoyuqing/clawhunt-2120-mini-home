"""target_path whitelist enforced through the service and the API (422)."""
from __future__ import annotations

import pytest

from app.errors import TargetPathNotAllowed
from app.services import home_layout as svc
from conftest import make_tenant


def test_valid_path_accepted(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    row = svc.create_entry(session, tenant, {
        "title": "大厅", "icon_file_id": "i", "target_path": "pages/index/index",
        "sort": 0, "visible_to": "all", "enabled": True,
    })
    session.commit()
    assert row.target_path == "pages/index/index"


@pytest.mark.parametrize("bad", [
    "http://evil.example/x",
    "pages/../etc/passwd",
    "javascript:alert(1)",
    "//evil.example/x",
    "wx:foo",
])
def test_target_path_outside_whitelist_is_rejected(session, tenant_ids, bad):
    tenant = make_tenant(tenant_ids)
    with pytest.raises(TargetPathNotAllowed) as ei:
        svc.create_entry(session, tenant, {
            "title": "坏路径", "icon_file_id": "i", "target_path": bad,
            "sort": 0, "visible_to": "all", "enabled": True,
        })
    assert ei.value.status_code == 422
    assert ei.value.code == "target_path_not_allowed"
    session.rollback()


def test_banner_path_is_validated(session, tenant_ids):
    tenant = make_tenant(tenant_ids)
    with pytest.raises(TargetPathNotAllowed):
        svc.create_banner(session, tenant, {
            "image_file_id": "img", "title": "b", "target_path": "http://evil/x",
            "sort": 0, "enabled": True,
        })
    session.rollback()


def test_api_rejects_bad_path_with_422(client, tenant_ids):
    hdr = {"X-Org-Id": str(tenant_ids["org"]), "X-Site-Id": str(tenant_ids["site"])}
    r = client.post("/api/admin/mini-home/entries", headers=hdr, json={
        "title": "坏路径", "icon_file_id": "i", "target_path": "javascript:alert(1)",
        "sort": 0, "visible_to": "all", "enabled": True,
    })
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "target_path_not_allowed"


def test_api_accepts_good_path(client, tenant_ids):
    hdr = {"X-Org-Id": str(tenant_ids["org"]), "X-Site-Id": str(tenant_ids["site"])}
    r = client.post("/api/admin/mini-home/entries", headers=hdr, json={
        "title": "大厅", "icon_file_id": "i", "target_path": "pkg-resource/hall/index",
        "sort": 0, "visible_to": "all", "enabled": True,
    })
    assert r.status_code == 201, r.text
