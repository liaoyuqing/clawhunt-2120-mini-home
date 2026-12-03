"""Configuration must fail fast when required env vars are absent."""
from __future__ import annotations

import pytest

from app.config import ConfigError, load_settings


def test_load_settings_ok():
    s = load_settings({"CLAWHUNT_DATABASE_URL": "postgresql+psycopg://a/b",
                       "CLAWHUNT_REDIS_URL": "redis://h:6379/0"})
    assert s.database_url.startswith("postgresql")
    assert s.redis_url.startswith("redis")


def test_missing_database_url_raises():
    with pytest.raises(ConfigError) as ei:
        load_settings({"CLAWHUNT_REDIS_URL": "redis://h"})
    assert "CLAWHUNT_DATABASE_URL" in str(ei.value)


def test_missing_redis_url_raises():
    with pytest.raises(ConfigError) as ei:
        load_settings({"CLAWHUNT_DATABASE_URL": "postgresql+psycopg://a/b"})
    assert "CLAWHUNT_REDIS_URL" in str(ei.value)


def test_blank_value_is_missing():
    with pytest.raises(ConfigError):
        load_settings({"CLAWHUNT_DATABASE_URL": "   ", "CLAWHUNT_REDIS_URL": "redis://h"})
