"""Demonstrate reliability patterns: circuit breaker, rate limiter, retry."""

import asyncio

from notification_engine.delivery.feedback import FeedbackProcessor
from notification_engine.delivery.retry import RetryPolicy
from notification_engine.delivery.worker import DeliveryWorker
from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import Notification, Platform, Priority
from notification_engine.monitoring.metrics import MetricsCollector
from notification_engine.providers.simulator import SimulatorProvider
from notification_engine.reliability.bulkhead import Bulkhead
from notification_engine.reliability.circuit_breaker import CircuitBreaker
from notification_engine.reliability.rate_limiter import TokenBucketRateLimiter
from notification_engine.routing.router import NotificationRouter
from notification_engine.store.db import NotificationDB
from notification_engine.store.repository import Repository


async def main():
    db = NotificationDB(":memory:")
    repo = Repository(db)
    registry = DeviceRegistry(repo)
    metrics = MetricsCollector()

    # Simulator with 60% failure rate to trigger circuit breaker
    simulator = SimulatorProvider(failure_rate=0.6, latency_ms=10.0)
    providers = {Platform.IOS: simulator}

    router = NotificationRouter(registry, providers)
    feedback = FeedbackProcessor(registry, metrics)

    # Reliability components
    circuit_breakers = {"simulator": CircuitBreaker("simulator", failure_threshold=3, recovery_timeout=2.0)}
    rate_limiters = {"simulator": TokenBucketRateLimiter(tokens_per_second=5, burst_size=10)}
    bulkheads = {"simulator": Bulkhead("simulator", max_concurrent=5)}
    retry_policy = RetryPolicy(max_attempts=2, base_delay=0.1, max_delay=1.0)

    worker = DeliveryWorker(
        router=router, repo=repo, feedback_processor=feedback, metrics=metrics,
        circuit_breakers=circuit_breakers, rate_limiters=rate_limiters,
        bulkheads=bulkheads, retry_policy=retry_policy,
    )

    # Register devices
    for i in range(5):
        registry.register(f"user-{i}", f"token-{i}", Platform.IOS)

    print("Sending 20 notifications through a 60% failure rate provider...")
    print("Watch the circuit breaker trip after consecutive failures.\n")

    for i in range(20):
        n = Notification(user_id=f"user-{i % 5}", title=f"Msg {i}", body="Test")
        repo.save_notification(n)
        attempts = await worker.process_notification(n)

        cb = circuit_breakers["simulator"]
        for a in attempts:
            status_icon = "OK" if a.status.value == "sent" else "FAIL"
            print(f"  [{status_icon}] Msg {i} -> {a.device_token} | CB: {cb.state.value}")

    snapshot = metrics.snapshot()
    print(f"\nResults: {snapshot['total_sent']} sent, {snapshot['total_failed']} failed")
    print(f"Circuit breaker final state: {circuit_breakers['simulator'].state.value}")


if __name__ == "__main__":
    asyncio.run(main())
