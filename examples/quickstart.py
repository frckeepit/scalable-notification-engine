"""Quickstart: Register a device and send a push notification."""

import asyncio

from notification_engine.delivery.feedback import FeedbackProcessor
from notification_engine.delivery.worker import DeliveryWorker
from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import Notification, Platform
from notification_engine.monitoring.metrics import MetricsCollector
from notification_engine.providers.simulator import SimulatorProvider
from notification_engine.routing.router import NotificationRouter
from notification_engine.store.db import NotificationDB
from notification_engine.store.repository import Repository


async def main():
    # Setup
    db = NotificationDB(":memory:")
    repo = Repository(db)
    registry = DeviceRegistry(repo)
    metrics = MetricsCollector()

    # Use simulator (no Apple/Google credentials needed)
    simulator = SimulatorProvider(latency_ms=50.0)
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}

    router = NotificationRouter(registry, providers)
    feedback = FeedbackProcessor(registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    # Register a device
    registry.register("alice", "alice-iphone-token", Platform.IOS)

    # Send a notification
    notification = Notification(user_id="alice", title="Welcome!", body="Your account is ready.")
    repo.save_notification(notification)
    attempts = await worker.process_notification(notification)

    for a in attempts:
        print(f"Delivered to {a.device_token}: {a.status.value} ({a.latency_ms:.0f}ms)")

    print(f"\nMetrics: {metrics.snapshot()}")


if __name__ == "__main__":
    asyncio.run(main())
