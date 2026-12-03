"""Shared FastAPI dependencies (DB session + home cache)."""
from __future__ import annotations

from fastapi import Request


def get_session(request: Request):
    """Yield a SQLAlchemy session for the duration of one request.

    The factory and engine are attached to `app.state` by :func:`create_app`,
    which lets tests inject an isolated test database without monkeypatching.
    """
    factory = request.app.state.session_factory
    session = factory()
    try:
        yield session
    finally:
        session.close()


def get_cache(request: Request):
    """Return the home-page cache adapter attached to `app.state`."""
    return request.app.state.cache
