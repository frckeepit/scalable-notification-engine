"""Bulkhead pattern - limits concurrent operations per provider."""

from __future__ import annotations

import asyncio


class Bulkhead:
    """Concurrency limiter using asyncio.Semaphore.

    Prevents one slow provider from consuming all worker capacity.
    Each provider gets its own bulkhead with a configurable max concurrency.
    """

    def __init__(self, name: str, max_concurrent: int = 100):
        self.name = name
        self.max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._active = 0

    async def acquire(self) -> bool:
        acquired = await asyncio.wait_for(self._semaphore.acquire(), timeout=5.0)
        if acquired:
            self._active += 1
        return acquired

    def release(self) -> None:
        self._semaphore.release()
        self._active = max(0, self._active - 1)

    @property
    def active_count(self) -> int:
        return self._active

    @property
    def available(self) -> int:
        return self.max_concurrent - self._active

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "max_concurrent": self.max_concurrent,
            "active": self._active,
            "available": self.available,
        }
