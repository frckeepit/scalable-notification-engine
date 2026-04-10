"""Send a rich notification with image, action buttons, and badge count."""

import asyncio

from notification_engine.delivery.feedback import FeedbackProcessor
from notification_engine.delivery.worker import DeliveryWorker
from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import Notification, Platform, Priority, RichContent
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
    simulator = SimulatorProvider(latency_ms=30.0)
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}
    router = NotificationRouter(registry, providers)
    feedback = FeedbackProcessor(registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    # Register devices
    registry.register("bob", "bob-iphone", Platform.IOS)
    registry.register("bob", "bob-pixel", Platform.ANDROID)

    # Rich notification with image and badge
    notification = Notification(
        user_id="bob",
        title="New Photo from Alice",
        body="Alice shared a photo with you",
        priority=Priority.HIGH,
        rich_content=RichContent(
            image_url="https://example.com/photo.jpg",
            badge_count=3,
            sound="default",
            category="photo_share",
        ),
        data_payload={"photo_id": "12345", "sender": "alice"},
    )

    repo.save_notification(notification)
    attempts = await worker.process_notification(notification)

    print(f"Sent to {len(attempts)} devices:")
    for a in attempts:
        print(f"  {a.device_token} ({a.provider}): {a.status.value}")


if __name__ == "__main__":
    asyncio.run(main())
