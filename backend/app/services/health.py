"""Dependency health checks used by the readiness endpoint."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

CheckFn = Callable[[], Awaitable[None]]


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: Literal["ok", "error"]
    latency_ms: float
    detail: str | None = None


def database_check(engine: AsyncEngine) -> CheckFn:
    async def check() -> None:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    return check


def redis_check(client: Redis) -> CheckFn:
    async def check() -> None:
        if not await client.ping():
            raise RuntimeError("PING returned a falsy response")

    return check


async def run_check(name: str, check: CheckFn, timeout_seconds: float) -> CheckResult:
    start = time.perf_counter()
    status: Literal["ok", "error"] = "ok"
    detail: str | None = None
    try:
        await asyncio.wait_for(check(), timeout=timeout_seconds)
    except TimeoutError:
        status, detail = "error", f"timed out after {timeout_seconds}s"
    except Exception as exc:  # report any dependency failure, never crash the probe
        status, detail = "error", type(exc).__name__
    latency = round((time.perf_counter() - start) * 1000, 2)
    return CheckResult(name=name, status=status, latency_ms=latency, detail=detail)


async def run_checks(checks: dict[str, CheckFn], timeout_seconds: float) -> list[CheckResult]:
    return list(
        await asyncio.gather(*(run_check(name, fn, timeout_seconds) for name, fn in checks.items()))
    )
