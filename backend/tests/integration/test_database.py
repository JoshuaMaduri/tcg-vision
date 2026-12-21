"""Runs migrations against a real, disposable PostgreSQL database.

WARNING: downgrades the target database to base. Point TCG_TEST_DATABASE_URL at a test DB only.
"""

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from redis.asyncio import Redis
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DBAPIError

from alembic import command
from app.db.base import Base
from app.db.session import create_engine as create_async_engine
from app.services.health import database_check, redis_check, run_check

pytestmark = pytest.mark.integration
BACKEND_DIR = Path(__file__).resolve().parents[2]


def _alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@pytest.fixture
def migrated_db(test_database_url: str) -> Iterator[str]:
    cfg = _alembic_config(test_database_url)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield test_database_url


def test_migration_creates_schema_matching_models(migrated_db: str) -> None:
    engine = create_engine(migrated_db)
    tables = set(inspect(engine).get_table_names())
    assert set(Base.metadata.tables) <= tables
    command.check(_alembic_config(migrated_db))  # raises if models and migrations drift
    engine.dispose()


def test_downgrade_and_upgrade_round_trip(migrated_db: str) -> None:
    cfg = _alembic_config(migrated_db)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_game_events_are_append_only(migrated_db: str) -> None:
    engine = create_engine(migrated_db)
    game_id = uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO games (id, game_system, game_format, status, configuration) "
                "VALUES (:id, 'yugioh', 'advanced', 'pending', '{}')"
            ),
            {"id": game_id},
        )
        conn.execute(
            text(
                "INSERT INTO game_events (game_id, event_type, event_data) "
                "VALUES (:id, 'CARD_DETECTED', '{}')"
            ),
            {"id": game_id},
        )
    for statement in ("UPDATE game_events SET event_type = 'X'", "DELETE FROM game_events"):
        with pytest.raises(DBAPIError, match="append-only"), engine.begin() as conn:
            conn.execute(text(statement))
    engine.dispose()


def test_pgvector_extension_installed(migrated_db: str) -> None:
    engine = create_engine(migrated_db)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")).scalar()
    engine.dispose()


async def test_real_dependency_checks(test_database_url: str, test_redis_url: str) -> None:
    engine = create_async_engine(test_database_url)
    redis = Redis.from_url(test_redis_url)
    try:
        assert (await run_check("postgres", database_check(engine), 5)).status == "ok"
        assert (await run_check("redis", redis_check(redis), 5)).status == "ok"
    finally:
        await redis.aclose()
        await engine.dispose()
