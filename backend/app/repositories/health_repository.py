import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class HealthRepository:
    """Repository responsible for executing database connectivity probes."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ping(self) -> float:
        """Execute a live SELECT 1 against PostgreSQL and return latency in milliseconds."""
        started = time.perf_counter()
        await self._session.execute(text("SELECT 1"))
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return round(elapsed_ms, 2)
