from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from app import __version__
from app.services.health import run_checks

router = APIRouter(tags=["health"])


class DependencyStatus(BaseModel):
    name: str
    status: Literal["ok", "error"]
    latency_ms: float
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str = "tcg-vision-backend"
    version: str = __version__
    checks: list[DependencyStatus] = []


@router.get("/health/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    """Process is up. Does not touch dependencies (safe for container restarts)."""
    return HealthResponse(status="ok")


@router.get("/health/ready", response_model=HealthResponse)
async def readiness(request: Request, response: Response) -> HealthResponse:
    """PostgreSQL and Redis are reachable. Returns 503 if any dependency fails."""
    settings = request.app.state.settings
    results = await run_checks(
        request.app.state.health_checks, settings.health_check_timeout_seconds
    )
    healthy = all(r.status == "ok" for r in results)
    if not healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if healthy else "degraded",
        checks=[DependencyStatus(**r.__dict__) for r in results],
    )
