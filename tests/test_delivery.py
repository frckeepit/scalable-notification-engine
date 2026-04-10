"""Tests for delivery worker end-to-end."""

import pytest

from notification_engine.delivery.feedback import FeedbackProcessor
from notification_engine.delivery.retry import RetryPolicy
from notification_engine.delivery.worker import DeliveryWorker
from notification_engine.models import DeliveryStatus, Notification, Platform
from notification_engine.providers.simulator import SimulatorProvider
from notification_engine.routing.router import NotificationRouter


@pytest.mark.asyncio
async def test_deliver_to_registered_devices(device_registry, repo, metrics, registered_user):
    simulator = SimulatorProvider(failure_rate=0.0, latency_ms=1.0)
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}
    router = NotificationRouter(device_registry, providers)
    feedback = FeedbackProcessor(device_registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    n = Notification(user_id="user1", title="Test", body="Hello")
    repo.save_notification(n)
    attempts = await worker.process_notification(n)

    assert len(attempts) == 2
    assert all(a.status == DeliveryStatus.SENT for a in attempts)
    assert all(a.latency_ms is not None for a in attempts)

    snapshot = metrics.snapshot()
    assert snapshot["total_sent"] == 2


@pytest.mark.asyncio
async def test_deliver_with_failures(device_registry, repo, metrics):
    device_registry.register("u1", "tok1", Platform.IOS)
    failing_sim = SimulatorProvider(failure_rate=1.0, latency_ms=1.0)
    providers = {Platform.IOS: failing_sim}
    router = NotificationRouter(device_registry, providers)
    feedback = FeedbackProcessor(device_registry, metrics)
    policy = RetryPolicy(max_attempts=2, base_delay=0.01)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics, retry_policy=policy)

    n = Notification(user_id="u1", title="Test", body="Hello")
    repo.save_notification(n)
    attempts = await worker.process_notification(n)

    assert len(attempts) == 1
    assert attempts[0].status == DeliveryStatus.FAILED
    snapshot = metrics.snapshot()
    assert snapshot["total_failed"] == 1


@pytest.mark.asyncio
async def test_no_devices_returns_empty(device_registry, repo, metrics):
    simulator = SimulatorProvider(latency_ms=1.0)
    providers = {Platform.IOS: simulator}
    router = NotificationRouter(device_registry, providers)
    feedback = FeedbackProcessor(device_registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    n = Notification(user_id="no_such_user", title="T", body="B")
    repo.save_notification(n)
    attempts = await worker.process_notification(n)
    assert len(attempts) == 0
