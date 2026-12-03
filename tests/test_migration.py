"""Alembic upgrade head / downgrade / re-upgrade round trip."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parent.parent
TEST_URL = os.environ.get("CLAWHUNT_TEST_DATABASE_URL", "").strip()


def _cfg() -> Config:
    os.environ["CLAWHUNT_DATABASE_URL"] = TEST_URL
    return Config(str(ROOT / "alembic.ini"))


def _tables(url: str) -> set[str]:
    eng = create_engine(url, future=True)
    try:
        return set(inspect(eng).get_table_names())
    finally:
        eng.dispose()


@pytest.mark.skipif(not TEST_URL, reason="no test DB")
def test_downgrade_one_then_upgrade_head():
    cfg = _cfg()
    command.upgrade(cfg, "head")
    assert {"mini_home_entries", "mini_home_banners"} <= _tables(TEST_URL)
    command.downgrade(cfg, "-1")
    tables_after = _tables(TEST_URL)
    assert "mini_home_entries" not in tables_after
    assert "mini_home_banners" not in tables_after
    command.upgrade(cfg, "head")
    assert {"mini_home_entries", "mini_home_banners"} <= _tables(TEST_URL)


@pytest.mark.skipif(not TEST_URL, reason="no test DB")
def test_alembic_check_has_no_drift():
    cfg = _cfg()
    command.upgrade(cfg, "head")
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=str(ROOT), capture_output=True, text=True,
        env={**os.environ, "CLAWHUNT_DATABASE_URL": TEST_URL},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
