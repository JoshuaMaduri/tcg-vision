import os

import pytest

from app.core.config import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(env="test", log_level="WARNING")


@pytest.fixture
def test_database_url() -> str:
    url = os.environ.get("TCG_TEST_DATABASE_URL")
    if not url:
        pytest.skip("TCG_TEST_DATABASE_URL not set")
    return url


@pytest.fixture
def test_redis_url() -> str:
    url = os.environ.get("TCG_TEST_REDIS_URL")
    if not url:
        pytest.skip("TCG_TEST_REDIS_URL not set")
    return url
