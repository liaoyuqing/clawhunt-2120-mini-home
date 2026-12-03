"""Alembic environment.

The database DSN is read only from the `CLAWHUNT_DATABASE_URL` environment
variable. A missing variable raises `ConfigError` so migrations never run
against an accidental default database.
"""
from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# Make the project root importable when alembic is invoked from anywhere.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ConfigError  # noqa: E402
from app.db import Base  # noqa: E402
import app.models  # noqa: E402,F401  (register models on Base.metadata)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    url = (os.environ.get("CLAWHUNT_DATABASE_URL") or "").strip()
    if not url:
        raise ConfigError("CLAWHUNT_DATABASE_URL is required for alembic")
    return url


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _database_url()
    connectable = engine_from_config(
        section, prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
