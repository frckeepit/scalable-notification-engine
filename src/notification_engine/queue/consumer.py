"""Redis Streams consumer group reader."""

from __future__ import annotations

import json
from typing import Any


class RedisConsumer:
    """Reads notification events from Redis Streams using consumer groups."""

    STREAM_PREFIX = "notifications:priority"
    GROUP_NAME = "notification-workers"

    def __init__(self, redis_client, consumer_name: str = "worker-1"):
        self._redis = redis_client
        self._consumer_name = consumer_name
        self._initialized_streams: set[str] = set()

    async def _ensure_group(self, stream_key: str) -> None:
        if stream_key in self._initialized_streams:
            return
        try:
            await self._redis.xgroup_create(stream_key, self.GROUP_NAME, id="0", mkstream=True)
        except Exception:
            pass  # Group already exists
        self._initialized_streams.add(stream_key)

    async def consume(self, priorities: list[int] | None = None, timeout: float = 1.0) -> dict[str, Any] | None:
        if priorities is None:
            priorities = [1, 2, 3, 4, 5]

        for priority in sorted(priorities):
            stream_key = f"{self.STREAM_PREFIX}:{priority}"
            await self._ensure_group(stream_key)

            results = await self._redis.xreadgroup(
                self.GROUP_NAME,
                self._consumer_name,
                {stream_key: ">"},
                count=1,
                block=int(timeout * 1000 // len(priorities)),
            )

            if results:
                for _stream, messages in results:
                    for message_id, fields in messages:
                        data = {}
                        for k, v in fields.items():
                            key = k.decode() if isinstance(k, bytes) else k
                            val = v.decode() if isinstance(v, bytes) else v
                            try:
                                data[key] = json.loads(val)
                            except (json.JSONDecodeError, TypeError):
                                data[key] = val
                        data["_message_id"] = message_id
                        data["_stream_key"] = stream_key
                        return data

        return None

    async def acknowledge(self, message_id: str, stream_key: str | None = None) -> None:
        if stream_key:
            await self._redis.xack(stream_key, self.GROUP_NAME, message_id)
