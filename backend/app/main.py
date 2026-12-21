import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app import __version__
from app.api import health
from app.api.v1 import router as v1_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.session import create_engine
from app.services.health import CheckFn, database_check, redis_check

logger = logging.getLogger("tcg_vision.backend")


def create_app(
    settings: Settings | None = None,
    health_checks: dict[str, CheckFn] | None = None,
) -> FastAPI:
    """Build the application.

    ``health_checks`` lets tests inject fake dependency probes; when omitted, real PostgreSQL and
    Redis clients are created on startup and closed on shutdown.
    """
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if health_checks is not None:
            app.state.health_checks = health_checks
            yield
            return
        engine = create_engine(settings.database_url)
        redis = Redis.from_url(settings.redis_url)
        app.state.db_engine = engine
        app.state.redis = redis
        app.state.health_checks = {
            "postgres": database_check(engine),
            "redis": redis_check(redis),
        }
        logger.info("backend started", extra={"env": settings.env, "version": __version__})
        try:
            yield
        finally:
            await redis.aclose()
            await engine.dispose()
            logger.info("backend stopped")

    app = FastAPI(title="TCG Vision API", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router)  # unversioned probes for Docker / orchestration
    app.include_router(v1_router)
    return app


app = create_app()
