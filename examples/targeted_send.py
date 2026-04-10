"""Send platform-targeted notifications: iOS-only, Android-only, or both."""

import asyncio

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
    db = NotificationDB(":memory:")
    repo = Repository(db)
    registry = DeviceRegistry(repo)
    metrics = MetricsCollector()
    simulator = SimulatorProvider(latency_ms=20.0)
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}
    router = NotificationRouter(registry, providers)
    feedback = FeedbackProcessor(registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    # User with both platforms
    registry.register("carol", "carol-iphone", Platform.IOS)
    registry.register("carol", "carol-samsung", Platform.ANDROID)

    # iOS-only: uses APNs-specific features
    ios_notif = Notification(
        user_id="carol",
        title="iOS Update",
        body="New iOS feature available",
        platform_target=Platform.IOS,
    )
    repo.save_notification(ios_notif)
    ios_attempts = await worker.process_notification(ios_notif)
    print(f"iOS-only: {len(ios_attempts)} device(s)")

    # Android-only
    android_notif = Notification(
        user_id="carol",
        title="Android Update",
        body="New Android feature available",
        platform_target=Platform.ANDROID,
    )
    repo.save_notification(android_notif)
    android_attempts = await worker.process_notification(android_notif)
    print(f"Android-only: {len(android_attempts)} device(s)")

    # Both platforms
    both_notif = Notification(
        user_id="carol",
        title="Universal Update",
        body="Available on all devices",
    )
    repo.save_notification(both_notif)
    both_attempts = await worker.process_notification(both_notif)
    print(f"Both platforms: {len(both_attempts)} device(s)")

    snapshot = metrics.snapshot()
    print(f"\nTotal deliveries: {snapshot['total_sent']}")


if __name__ == "__main__":
    asyncio.run(main())
