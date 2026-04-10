"""Retry policy with exponential backoff and jitter."""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass

from notification_engine.models import Notification, ProviderResult
from notification_engine.providers.base import PushProvider


@dataclass
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0

    def delay_for_attempt(self, attempt: int, retry_after: float | None = None) -> float:
        """Calculate delay with exponential backoff + jitter."""
        if retry_after and retry_after > 0:
            return retry_after

        delay = self.base_delay * (2 ** (attempt - 1))
        delay = min(delay, self.max_delay)
        # Add jitter: 50-150% of calculated delay
        jitter = random.uniform(0.5, 1.5)
        return delay * jitter


async def send_with_retry(
    provider: PushProvider,
    token: str,
    notification: Notification,
    policy: RetryPolicy | None = None,
) -> tuple[ProviderResult, int]:
    """Send a notification with retry logic. Returns (result, attempts_made)."""
    if policy is None:
        policy = RetryPolicy()

    last_result = ProviderResult(success=False, error="No attempts made")
    for attempt in range(1, policy.max_attempts + 1):
        result = await provider.send(token, notification)

        if result.success:
            return result, attempt

        if result.should_invalidate_token:
            return result, attempt  # Don't retry invalid tokens

        last_result = result

        if attempt < policy.max_attempts:
            delay = policy.delay_for_attempt(attempt, result.retry_after)
            await asyncio.sleep(delay)

    return last_result, policy.max_attempts
