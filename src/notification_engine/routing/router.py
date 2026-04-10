"""Platform routing and device fan-out."""

from __future__ import annotations

from dataclasses import dataclass

from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import DeviceToken, Notification, Platform
from notification_engine.providers.base import PushProvider


@dataclass
class DeliveryTask:
    """A single device-level delivery: one notification -> one device -> one provider."""

    notification: Notification
    device: DeviceToken
    provider: PushProvider


class NotificationRouter:
    """Routes notifications to the correct provider based on device platform.

    Handles fan-out: one notification to a user becomes N delivery tasks
    (one per registered device).
    """

    def __init__(self, device_registry: DeviceRegistry, providers: dict[Platform, PushProvider]):
        self.device_registry = device_registry
        self.providers = providers

    def route(self, notification: Notification) -> list[DeliveryTask]:
        devices = self.device_registry.fan_out(notification.user_id, notification.platform_target)
        tasks = []
        for device in devices:
            provider = self.providers.get(device.platform)
            if provider is None:
                continue
            tasks.append(DeliveryTask(notification=notification, device=device, provider=provider))
        return tasks
