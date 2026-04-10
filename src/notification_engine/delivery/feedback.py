"""Process provider feedback: token invalidation, delivery receipts."""

from __future__ import annotations

from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import ProviderResult
from notification_engine.monitoring.metrics import MetricsCollector


class FeedbackProcessor:
    """Handles feedback from providers after delivery attempts.

    - Deactivates invalid device tokens (APNs BadDeviceToken, FCM NOT_FOUND)
    - Updates delivery metrics
    """

    def __init__(self, device_registry: DeviceRegistry, metrics: MetricsCollector | None = None):
        self.device_registry = device_registry
        self.metrics = metrics

    def process(self, token: str, result: ProviderResult) -> None:
        if result.should_invalidate_token:
            self.device_registry.deactivate(token)
            if self.metrics:
                self.metrics.record_token_invalidation()
