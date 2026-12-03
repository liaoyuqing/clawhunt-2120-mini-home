"""FastAPI application factory."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.home import router as home_router
from app.cache import HomeCache
from app.config import Settings
from app.db import make_engine, make_session_factory
from app.errors import AppError


def create_app(settings: Settings, cache=None, engine=None) -> FastAPI:
    """Build the FastAPI app.

    settings carries the mandatory database and redis DSNs. cache and engine
    may be supplied for tests; otherwise they are built from settings.
    """
    engine = engine or make_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    if cache is None:
        import redis  # imported lazily so tests need no live Redis

        cache = redis.Redis.from_url(settings.redis_url, decode_responses=False)

    app = FastAPI(title="mini home layout admin", version="1.0.0")
    app.state.engine = engine
    app.state.session_factory = session_factory
    # cache is a redis-like client; wrap it so handlers get invalidate().
    app.state.cache = HomeCache(cache)

    @app.exception_handler(AppError)
    async def _app_error_handler(_request: Request, exc: AppError):  # noqa: ANN001
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    app.include_router(home_router)
    return app
