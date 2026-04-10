"""Async delivery worker - consumes from queue, routes, delivers, records."""

from __future__ import annotations

import asyncio
import logging
import time

from notification_engine.delivery.feedback import FeedbackProcessor
from notification_engine.delivery.retry import RetryPolicy, send_with_retry
from notification_engine.models import DeliveryAttempt, DeliveryStatus, Notification
from notification_engine.monitoring.metrics import MetricsCollector
from notification_engine.reliability.bulkhead import Bulkhead
from notification_engine.reliability.circuit_breaker import CircuitBreaker
from notification_engine.reliability.rate_limiter import TokenBucketRateLimiter
from notification_engine.routing.ranking import is_critical
from notification_engine.routing.router import DeliveryTask, NotificationRouter
from notification_engine.store.repository import Repository

logger = logging.getLogger(__name__)


class DeliveryWorker:
    """Main worker loop that processes notification delivery tasks.

    Integrates all reliability patterns: circuit breaker, rate limiter,
    bulkhead, and retry with backoff.
    """

    def __init__(
        self,
        router: NotificationRouter,
        repo: Repository,
        feedback_processor: FeedbackProcessor,
        metrics: MetricsCollector,
        circuit_breakers: dict[str, CircuitBreaker] | None = None,
        rate_limiters: dict[str, TokenBucketRateLimiter] | None = None,
        bulkheads: dict[str, Bulkhead] | None = None,
        retry_policy: RetryPolicy | None = None,
    ):
        self.router = router
        self.repo = repo
        self.feedback_processor = feedback_processor
        self.metrics = metrics
        self.circuit_breakers = circuit_breakers or {}
        self.rate_limiters = rate_limiters or {}
        self.bulkheads = bulkheads or {}
        self.retry_policy = retry_policy or RetryPolicy()

    async def process_notification(self, notification: Notification) -> list[DeliveryAttempt]:
        """Process a single notification: route, fan out, deliver to all devices."""
        tasks = self.router.route(notification)
        if not tasks:
            logger.warning("No devices found for user %s", notification.user_id)
            return []

        attempts = []
        for task in tasks:
            attempt = await self._deliver_task(task)
            attempts.append(attempt)

        return attempts

    async def _deliver_task(self, task: DeliveryTask) -> DeliveryAttempt:
        """Deliver to a single device with all reliability patterns applied."""
        provider_name = task.provider.name
        notification = task.notification

        # Check circuit breaker
        cb = self.circuit_breakers.get(provider_name)
        if cb and not cb.allow_request():
            attempt = DeliveryAttempt(
                notification_id=notification.id,
                device_token=task.device.token,
                provider=provider_name,
                status=DeliveryStatus.FAILED,
                error=f"Circuit breaker open for {provider_name}",
            )
            self.repo.record_attempt(attempt)
            self.metrics.record_delivery(provider_name, success=False)
            return attempt

        # Check rate limiter (skip for critical)
        rl = self.rate_limiters.get(provider_name)
        if rl and not is_critical(notification) and not rl.allow():
            attempt = DeliveryAttempt(
                notification_id=notification.id,
                device_token=task.device.token,
                provider=provider_name,
                status=DeliveryStatus.FAILED,
                error="Rate limited",
            )
            self.repo.record_attempt(attempt)
            self.metrics.record_delivery(provider_name, success=False)
            return attempt

        # Acquire bulkhead
        bh = self.bulkheads.get(provider_name)
        if bh:
            try:
                await bh.acquire()
            except asyncio.TimeoutError:
                attempt = DeliveryAttempt(
                    notification_id=notification.id,
                    device_token=task.device.token,
                    provider=provider_name,
                    status=DeliveryStatus.FAILED,
                    error="Bulkhead full",
                )
                self.repo.record_attempt(attempt)
                self.metrics.record_delivery(provider_name, success=False)
                return attempt

        try:
            start = time.monotonic()
            result, attempts_made = await send_with_retry(
                task.provider, task.device.token, notification, self.retry_policy,
            )
            latency_ms = (time.monotonic() - start) * 1000

            # Update circuit breaker
            if cb:
                if result.success:
                    cb.record_success()
                else:
                    cb.record_failure()

            # Process feedback (token invalidation, etc.)
            self.feedback_processor.process(task.device.token, result)

            status = DeliveryStatus.SENT if result.success else DeliveryStatus.FAILED
            attempt = DeliveryAttempt(
                notification_id=notification.id,
                device_token=task.device.token,
                provider=provider_name,
                status=status,
                attempt_number=attempts_made,
                provider_message_id=result.provider_message_id,
                error=result.error,
                latency_ms=round(latency_ms, 2),
            )
            self.repo.record_attempt(attempt)
            self.metrics.record_delivery(provider_name, success=result.success, latency_ms=latency_ms)

            return attempt

        finally:
            if bh:
                bh.release()
