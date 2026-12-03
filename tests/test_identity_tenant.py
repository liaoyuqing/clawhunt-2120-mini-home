"""Tenant headers are mandatory, valid UUIDs, and isolate data."""
from __future__ import annotations

import uuid


def test_missing_org_header_422(client):
    r = client.get("/api/admin/mini-home/entries", headers={"X-Site-Id": str(uuid.uuid4())})
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "missing_org_header"


def test_missing_site_header_422(client):
    r = client.get("/api/admin/mini-home/entries", headers={"X-Org-Id": str(uuid.uuid4())})
    assert r.status_code == 422
    assert r.json()["code"] == "missing_site_header"


def test_non_uuid_header_422(client):
    r = client.get("/api/admin/mini-home/entries",
                   headers={"X-Org-Id": "not-a-uuid", "X-Site-Id": str(uuid.uuid4())})
    assert r.status_code == 422
    assert r.json()["code"] == "invalid_tenant_header"


def test_cross_tenant_access_returns_404(client, tenant_ids):
    org_a, site_a = str(tenant_ids["org"]), str(tenant_ids["site"])
    hdr_a = {"X-Org-Id": org_a, "X-Site-Id": site_a}
    r = client.post("/api/admin/mini-home/entries", headers=hdr_a, json={
        "title": "大厅", "icon_file_id": "i", "target_path": "pkg-resource/hall/index",
        "sort": 0, "visible_to": "all", "enabled": True,
    })
    entry_id = r.json()["id"]
    hdr_b = {"X-Org-Id": str(uuid.uuid4()), "X-Site-Id": str(uuid.uuid4())}
    r = client.patch(f"/api/admin/mini-home/entries/{entry_id}", headers=hdr_b, json={"title": "私改"})
    assert r.status_code == 404, r.text


def test_permission_required(client, tenant_ids):
    hdr = {"X-Org-Id": str(tenant_ids["org"]), "X-Site-Id": str(tenant_ids["site"]),
           "X-Permissions": "something.else"}
    r = client.get("/api/admin/mini-home/entries", headers=hdr)
    assert r.status_code == 403, r.text
    assert r.json()["code"] == "permission_denied"


def test_soft_deleted_rows_hidden(client, tenant_ids):
    hdr = {"X-Org-Id": str(tenant_ids["org"]), "X-Site-Id": str(tenant_ids["site"])}
    r = client.post("/api/admin/mini-home/entries", headers=hdr, json={
        "title": "大厅", "icon_file_id": "i", "target_path": "pkg-resource/hall/index",
        "sort": 0, "visible_to": "all", "enabled": True,
    })
    entry_id = r.json()["id"]
    client.delete(f"/api/admin/mini-home/entries/{entry_id}", headers=hdr)
    listing = client.get("/api/admin/mini-home/entries", headers=hdr).json()
    assert all(item["id"] != entry_id for item in listing)
