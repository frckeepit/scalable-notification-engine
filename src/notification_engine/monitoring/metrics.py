"""In-process metrics collection: delivery counts, latency percentiles."""

from __future__ import annotations

import bisect
import threading
from collections import defaultdict


class MetricsCollector:
    """Thread-safe in-process metrics for notification delivery."""

    def __init__(self):
        self._lock = threading.Lock()
        self._total_sent = 0
        self._total_failed = 0
        self._tokens_invalidated = 0
        self._by_provider: dict[str, dict[str, int]] = defaultdict(lambda: {"sent": 0, "failed": 0})
        self._latencies: list[float] = []

    def record_delivery(self, provider: str, success: bool, latency_ms: float | None = None) -> None:
        with self._lock:
            if success:
                self._total_sent += 1
                self._by_provider[provider]["sent"] += 1
            else:
                self._total_failed += 1
                self._by_provider[provider]["failed"] += 1
            if latency_ms is not None:
                bisect.insort(self._latencies, latency_ms)
                # Keep bounded
                if len(self._latencies) > 10000:
                    self._latencies = self._latencies[-5000:]

    def record_token_invalidation(self) -> None:
        with self._lock:
            self._tokens_invalidated += 1

    def _percentile(self, p: float) -> float | None:
        if not self._latencies:
            return None
        idx = int(len(self._latencies) * p / 100.0)
        idx = min(idx, len(self._latencies) - 1)
        return self._latencies[idx]

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "total_sent": self._total_sent,
                "total_failed": self._total_failed,
                "tokens_invalidated": self._tokens_invalidated,
                "by_provider": dict(self._by_provider),
                "latency": {
                    "p50": self._percentile(50),
                    "p95": self._percentile(95),
                    "p99": self._percentile(99),
                    "sample_count": len(self._latencies),
                },
            }

    def reset(self) -> None:
        with self._lock:
            self._total_sent = 0
            self._total_failed = 0
            self._tokens_invalidated = 0
            self._by_provider.clear()
            self._latencies.clear()
