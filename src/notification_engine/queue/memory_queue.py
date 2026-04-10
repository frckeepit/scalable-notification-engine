"""In-memory priority queue for dev/test mode (no Redis required)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any


@dataclass(order=True)
class _PrioritizedItem:
    priority: int
    data: dict = field(compare=False)


class MemoryQueue:
    """Async in-memory priority queue. Drop-in replacement for Redis Streams in dev mode."""

    def __init__(self):
        self._queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self._pending: dict[str, dict] = {}

    async def publish(self, data: dict[str, Any], priority: int = 3) -> str:
        message_id = f"mem-{id(data)}-{priority}"
        item = _PrioritizedItem(priority=priority, data={**data, "_message_id": message_id})
        await self._queue.put(item)
        return message_id

    async def consume(self, timeout: float = 1.0) -> dict[str, Any] | None:
        try:
            item = await asyncio.wait_for(self._queue.get(), timeout=timeout)
            message_id = item.data.get("_message_id", "unknown")
            self._pending[message_id] = item.data
            return item.data
        except asyncio.TimeoutError:
            return None

    async def acknowledge(self, message_id: str) -> None:
        self._pending.pop(message_id, None)

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()
