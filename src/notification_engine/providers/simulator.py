"""Local simulator provider for demos and testing. No external service needed."""

from __future__ import annotations

import asyncio
import random
import time
import uuid

from notification_engine.models import Notification, ProviderResult
from notification_engine.providers.base import PushProvider


class SimulatorProvider(PushProvider):
    """Simulates push notification delivery with configurable failure rate and latency.

    Logs all deliveries. Useful for demos, testing reliability patterns,
    and load testing without Apple/Google credentials.
    """

    def __init__(self, failure_rate: float = 0.0, latency_ms: float = 50.0, log_deliveries: bool = True):
        self.failure_rate = failure_rate
        self.latency_ms = latency_ms
        self.log_deliveries = log_deliveries
        self.delivery_log: list[dict] = []

    @property
    def name(self) -> str:
        return "simulator"

    async def send(self, token: str, notification: Notification) -> ProviderResult:
        # Simulate network latency
        jitter = random.uniform(0.5, 1.5)
        await asyncio.sleep(self.latency_ms * jitter / 1000.0)

        # Simulate failures
        if random.random() < self.failure_rate:
            error_type = random.choice(["timeout", "server_error", "invalid_token", "rate_limited"])
            entry = {
                "token": token, "notification_id": notification.id, "title": notification.title,
                "status": "failed", "error": error_type, "timestamp": time.time(),
            }
            if self.log_deliveries:
                self.delivery_log.append(entry)

            return ProviderResult(
                success=False,
                error=f"Simulated {error_type}",
                should_invalidate_token=(error_type == "invalid_token"),
                retry_after=5.0 if error_type == "rate_limited" else None,
            )

        message_id = f"sim-{uuid.uuid4().hex[:12]}"
        entry = {
            "token": token, "notification_id": notification.id, "title": notification.title,
            "body": notification.body, "status": "sent", "message_id": message_id, "timestamp": time.time(),
        }
        if self.log_deliveries:
            self.delivery_log.append(entry)

        return ProviderResult(success=True, provider_message_id=message_id)
