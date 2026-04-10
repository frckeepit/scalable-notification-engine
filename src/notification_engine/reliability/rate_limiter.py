"""Token bucket rate limiter for per-provider and per-user throttling."""

from __future__ import annotations

import time


class TokenBucketRateLimiter:
    """Token bucket algorithm for rate limiting.

    Tokens are added at a fixed rate. Each request consumes one token.
    If no tokens are available, the request is rejected.
    """

    def __init__(self, tokens_per_second: float = 100.0, burst_size: int = 50):
        self.tokens_per_second = tokens_per_second
        self.burst_size = burst_size
        self._tokens: float = float(burst_size)
        self._last_refill: float = time.monotonic()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(
            float(self.burst_size),
            self._tokens + elapsed * self.tokens_per_second,
        )
        self._last_refill = now

    def allow(self) -> bool:
        self._refill()
        if self._tokens >= 1.0:
            self._tokens -= 1.0
            return True
        return False

    def wait_time(self) -> float:
        """Seconds until a token is available."""
        self._refill()
        if self._tokens >= 1.0:
            return 0.0
        deficit = 1.0 - self._tokens
        return deficit / self.tokens_per_second

    @property
    def available_tokens(self) -> float:
        self._refill()
        return self._tokens

    def to_dict(self) -> dict:
        return {
            "tokens_per_second": self.tokens_per_second,
            "burst_size": self.burst_size,
            "available_tokens": round(self.available_tokens, 2),
        }
