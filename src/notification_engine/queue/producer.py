"""Redis Streams producer for publishing notification events."""

from __future__ import annotations

import json
from typing import Any


class RedisProducer:
    """Publishes notification events to Redis Streams, keyed by priority."""

    STREAM_PREFIX = "notifications:priority"
    MAX_STREAM_LEN = 10000

    def __init__(self, redis_client):
        self._redis = redis_client

    async def publish(self, data: dict[str, Any], priority: int = 3) -> str:
        stream_key = f"{self.STREAM_PREFIX}:{priority}"
        payload = {k: json.dumps(v) if isinstance(v, (dict, list)) else str(v) for k, v in data.items()}
        message_id = await self._redis.xadd(stream_key, payload, maxlen=self.MAX_STREAM_LEN)
        return message_id

    async def acknowledge(self, message_id: str) -> None:
        pass  # Acknowledgment handled by consumer group
