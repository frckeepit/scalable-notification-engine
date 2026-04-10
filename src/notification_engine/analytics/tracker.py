"""Notification open/dismiss/action event tracking."""

from __future__ import annotations

from notification_engine.models import DeliveryStatus
from notification_engine.store.repository import Repository


class AnalyticsTracker:
    """Tracks user interactions with delivered notifications."""

    def __init__(self, repo: Repository):
        self.repo = repo

    def record_open(self, notification_id: str, device_token: str) -> None:
        """Record that a user opened a notification."""
        attempts = self.repo.get_attempts_for_notification(notification_id)
        for attempt in attempts:
            if attempt.device_token == device_token and attempt.status == DeliveryStatus.SENT:
                self.repo.update_attempt_status(attempt.id, DeliveryStatus.OPENED)
                break

    def get_open_rate(self) -> dict:
        """Compute open rate across all delivered notifications."""
        stats = self.repo.get_delivery_stats()
        by_status = stats.get("by_status", {})
        sent = by_status.get("sent", 0) + by_status.get("delivered", 0) + by_status.get("opened", 0)
        opened = by_status.get("opened", 0)
        rate = opened / sent if sent > 0 else 0.0
        return {"total_sent": sent, "total_opened": opened, "open_rate": round(rate, 4)}
