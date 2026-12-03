"""ASGI entry point.

Reads the mandatory environment variables and fails fast when any of them is
missing (app.config.ConfigError), then serves the admin API.
"""
from __future__ import annotations

from app.config import load_settings
from app.main import create_app

settings = load_settings()
app = create_app(settings)
