import asyncio

import httpx
import pytest
from asgi_lifespan import LifespanManager

from app.core.config import Settings
from app.main import create_app
from app.services.health import CheckFn, run_check


async def _ok() -> None:
    return None


async def _fail() -> None:
    raise ConnectionRefusedError("nope")


async def _slow() -> None:
    await asyncio.sleep(1)


async def _get(settings: Settings, checks: dict[str, CheckFn], path: str) -> httpx.Response:
    app = create_app(settings, health_checks=checks)
    async with LifespanManager(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path)


@pytest.mark.parametrize("path", ["/health/live", "/api/v1/health/live"])
async def test_liveness_does_not_touch_dependencies(settings: Settings, path: str) -> None:
    response = await _get(settings, {"postgres": _fail}, path)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == []


async def test_readiness_ok_when_all_dependencies_ok(settings: Settings) -> None:
    response = await _get(settings, {"postgres": _ok, "redis": _ok}, "/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert {c["name"]: c["status"] for c in body["checks"]} == {"postgres": "ok", "redis": "ok"}


async def test_readiness_503_when_a_dependency_fails(settings: Settings) -> None:
    response = await _get(settings, {"postgres": _ok, "redis": _fail}, "/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    redis = next(c for c in body["checks"] if c["name"] == "redis")
    # Only the exception type is exposed, never connection strings or messages.
    assert redis == {**redis, "status": "error", "detail": "ConnectionRefusedError"}


async def test_check_timeout_is_reported() -> None:
    result = await run_check("slow", _slow, timeout_seconds=0.05)
    assert result.status == "error"
    assert result.detail is not None and "timed out" in result.detail
