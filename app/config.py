"""Runtime configuration.

Configuration is read exclusively from environment variables. A missing
required variable raises :class:`ConfigError` so the process fails fast at
startup instead of silently running with an unsafe default.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


class ConfigError(RuntimeError):
    """Raised when a required environment variable is missing or blank."""


@dataclass(frozen=True)
class Settings:
    """Resolved runtime settings."""

    database_url: str
    redis_url: str


def load_settings(env: dict | None = None) -> Settings:
    """Build :class:`Settings` from the environment.

    Both `CLAWHUNT_DATABASE_URL` and `CLAWHUNT_REDIS_URL` are mandatory. There
    is deliberately no fallback value: a deployment that forgets either one is
    misconfigured and must not start.
    """
    source = os.environ if env is None else env
    required = {
        "CLAWHUNT_DATABASE_URL": "PostgreSQL DSN used by the application",
        "CLAWHUNT_REDIS_URL": "Redis DSN used for the home page cache",
    }
    missing = [name for name in required if not (source.get(name) or "").strip()]
    if missing:
        raise ConfigError(
            "missing required environment variable(s): " + ", ".join(sorted(missing))
        )
    return Settings(
        database_url=source["CLAWHUNT_DATABASE_URL"].strip(),
        redis_url=source["CLAWHUNT_REDIS_URL"].strip(),
    )
