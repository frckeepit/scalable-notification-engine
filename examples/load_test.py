"""Load test: generate high-throughput notifications and measure performance."""

import asyncio
import random
import time

from notification_engine.delivery.feedback import FeedbackProcessor
from notification_engine.delivery.worker import DeliveryWorker
from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import Notification, Platform, Priority
from notification_engine.monitoring.metrics import MetricsCollector
from notification_engine.providers.simulator import SimulatorProvider
from notification_engine.routing.router import NotificationRouter
from notification_engine.store.db import NotificationDB
from notification_engine.store.repository import Repository


async def main():
    num_users = 500
    num_notifications = 2000

    db = NotificationDB(":memory:")
    repo = Repository(db)
    registry = DeviceRegistry(repo)
    metrics = MetricsCollector()

    simulator = SimulatorProvider(failure_rate=0.02, latency_ms=20.0, log_deliveries=False)
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}
    router = NotificationRouter(registry, providers)
    feedback = FeedbackProcessor(registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    # Register users with 1-3 devices each
    print(f"Registering {num_users} users...")
    for i in range(num_users):
        registry.register(f"user-{i}", f"tok-{i}-ios", Platform.IOS)
        if random.random() < 0.4:
            registry.register(f"user-{i}", f"tok-{i}-android", Platform.ANDROID)

    print(f"Sending {num_notifications} notifications...")
    start = time.monotonic()

    for i in range(num_notifications):
        user_id = f"user-{random.randint(0, num_users - 1)}"
        priority = random.choices([1, 2, 3, 4, 5], weights=[2, 8, 60, 20, 10])[0]
        n = Notification(user_id=user_id, title=f"Notification {i}", body="Load test", priority=Priority(priority))
        repo.save_notification(n)
        await worker.process_notification(n)

    elapsed = time.monotonic() - start
    snapshot = metrics.snapshot()

    print(f"\n--- Load Test Results ---")
    print(f"Duration: {elapsed:.1f}s")
    print(f"Notifications: {num_notifications}")
    print(f"Throughput: {num_notifications / elapsed:.0f} notifications/sec")
    print(f"Deliveries: {snapshot['total_sent']} sent, {snapshot['total_failed']} failed")
    print(f"Success rate: {snapshot['total_sent'] / (snapshot['total_sent'] + snapshot['total_failed']):.1%}")

    lat = snapshot["latency"]
    if lat["p50"] is not None:
        print(f"Latency: p50={lat['p50']:.0f}ms  p95={lat['p95']:.0f}ms  p99={lat['p99']:.0f}ms")


if __name__ == "__main__":
    asyncio.run(main())
