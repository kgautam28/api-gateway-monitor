"""Async health checker for API endpoints."""

import asyncio
import aiohttp
import time
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class HealthCheckResult:
    def __init__(
        self,
        endpoint_name: str,
        url: str,
        status_code: Optional[int],
        latency_ms: float,
        is_healthy: bool,
        error: Optional[str] = None,
        timestamp: Optional[str] = None,
    ):
        self.endpoint_name = endpoint_name
        self.url = url
        self.status_code = status_code
        self.latency_ms = round(latency_ms, 2)
        self.is_healthy = is_healthy
        self.error = error
        self.timestamp = timestamp or datetime.now().isoformat()

    def to_dict(self) -> dict:
        return {
            "endpoint_name": self.endpoint_name,
            "url": self.url,
            "status_code": self.status_code,
            "latency_ms": self.latency_ms,
            "is_healthy": self.is_healthy,
            "error": self.error,
            "timestamp": self.timestamp,
        }


async def check_endpoint(
    session: aiohttp.ClientSession,
    name: str,
    url: str,
    method: str = "GET",
    timeout_seconds: int = 10,
) -> HealthCheckResult:
    """Check a single endpoint's health."""
    start = time.monotonic()
    try:
        async with session.request(
            method, url, timeout=aiohttp.ClientTimeout(total=timeout_seconds)
        ) as response:
            latency = (time.monotonic() - start) * 1000
            is_healthy = 200 <= response.status < 400
            return HealthCheckResult(
                endpoint_name=name,
                url=url,
                status_code=response.status,
                latency_ms=latency,
                is_healthy=is_healthy,
            )
    except asyncio.TimeoutError:
        latency = (time.monotonic() - start) * 1000
        return HealthCheckResult(
            endpoint_name=name,
            url=url,
            status_code=None,
            latency_ms=latency,
            is_healthy=False,
            error="Timeout",
        )
    except aiohttp.ClientError as e:
        latency = (time.monotonic() - start) * 1000
        return HealthCheckResult(
            endpoint_name=name,
            url=url,
            status_code=None,
            latency_ms=latency,
            is_healthy=False,
            error=str(e),
        )


async def check_all_endpoints(
    endpoints: list[dict], timeout_seconds: int = 10
) -> list[HealthCheckResult]:
    """Check all endpoints concurrently."""
    async with aiohttp.ClientSession() as session:
        tasks = [
            check_endpoint(
                session,
                ep["name"],
                ep["url"],
                ep.get("method", "GET"),
                timeout_seconds,
            )
            for ep in endpoints
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    checked = []
    for ep, result in zip(endpoints, results):
        if isinstance(result, Exception):
            checked.append(
                HealthCheckResult(
                    endpoint_name=ep["name"],
                    url=ep["url"],
                    status_code=None,
                    latency_ms=0,
                    is_healthy=False,
                    error=str(result),
                )
            )
        else:
            checked.append(result)

    return checked
