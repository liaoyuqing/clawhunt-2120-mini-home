"""Pytest fixtures for the mini home layout service.

The suite runs against a real PostgreSQL 16 database (the `mini_home` DDL
uses PG-specific types: UUID, timezone-aware timestamps, a native ENUM and
transaction advisory locks). The DSN is taken from
`CLAWHUNT_TEST_DATABASE_URL`; pointing it at a throwaway database is expected.
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

TEST_URL = os.environ.get("CLAWHUNT_TEST_DATABASE_URL", "").strip()


def _require_url() -> str:
    if not TEST_URL:
        pytest.skip("CLAWHUNT_TEST_DATABASE_URL is not set")
    return TEST_URL


def _reset_public_schema(engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


def _alembic_config() -> Config:
    return Config(str(ROOT / "alembic.ini"))


@pytest.fixture(scope="session")
def engine():
    url = _require_url()
    eng = create_engine(url, future=True)
    _reset_public_schema(eng)
    os.environ["CLAWHUNT_DATABASE_URL"] = url
    command.upgrade(_alembic_config(), "head")
    yield eng
    eng.dispose()


@pytest.fixture()
def session(engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    sess = factory()
    try:
        yield sess
    finally:
        sess.rollback()
        sess.close()


@pytest.fixture(autouse=True)
def clean_tables(engine):
    """Truncate both tables before every test for a clean slice."""
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE mini_home_entries, mini_home_banners RESTART IDENTITY CASCADE"))
    yield


class FakeCache:
    """In-memory stand-in for a redis client used by `HomeCache`."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.versions: dict[str, int] = {}
        self.deleted: list[str] = []

    def incr(self, key: str) -> int:
        self.versions[key] = self.versions.get(key, 0) + 1
        self.store[key] = str(self.versions[key])
        return self.versions[key]

    def get(self, key: str):
        return self.store.get(key)

    def scan_iter(self, match: str | None = None):
        import fnmatch

        pattern = match or "*"
        for key in list(self.store.keys()):
            if fnmatch.fnmatch(key, pattern):
                yield key

    def delete(self, key: str) -> int:
        self.deleted.append(key)
        existed = 1 if key in self.store else 0
        self.store.pop(key, None)
        return existed


@pytest.fixture()
def fake_cache():
    return FakeCache()


@pytest.fixture()
def tenant_ids():
    return {"org": uuid.uuid4(), "site": uuid.uuid4(), "user": uuid.uuid4()}


def make_tenant(ids):
    from app.identity import Tenant

    return Tenant(org_id=ids["org"], site_id=ids["site"], user_id=ids["user"])


def entry_payload(**over):
    data = {
        "title": "大厅",
        "icon_file_id": "icon-hall",
        "target_path": "pkg-resource/hall/index",
        "sort": 0,
        "visible_to": "all",
        "enabled": True,
    }
    data.update(over)
    return data


def banner_payload(**over):
    data = {
        "image_file_id": "img-banner-1",
        "title": "banner one",
        "target_path": "pkg-activity/list/index",
        "sort": 0,
        "enabled": True,
    }
    data.update(over)
    return data


@pytest.fixture()
def client(engine, fake_cache):
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    settings = Settings(database_url=TEST_URL or "postgresql+psycopg://unused/unused",
                        redis_url="redis://unused")
    app = create_app(settings, cache=fake_cache, engine=engine)
    with TestClient(app) as tc:
        tc.headers.update({
            "X-Permissions": "mini_home.manage",
        })
        yield tc
