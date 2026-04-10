"""Notification coalescing - batch similar notifications within a time window."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from notification_engine.models import Notification


@dataclass
class CoalescedGroup:
    """A group of notifications merged into one delivery."""

    collapse_key: str
    user_id: str
    notifications: list[Notification] = field(default_factory=list)
    first_seen: float = field(default_factory=time.monotonic)

    @property
    def count(self) -> int:
        return len(self.notifications)

    def merged_notification(self) -> Notification:
        """Create a single notification representing the group."""
        latest = self.notifications[-1]
        if self.count == 1:
            return latest

        return Notification(
            user_id=self.user_id,
            title=latest.title,
            body=f"You have {self.count} new notifications",
            priority=min(n.priority for n in self.notifications),
            platform_target=latest.platform_target,
            collapse_key=self.collapse_key,
            data_payload={"coalesced_count": str(self.count), "original_ids": ",".join(n.id for n in self.notifications)},
        )


class NotificationCoalescer:
    """Groups notifications with the same collapse_key + user_id within a time window.

    Prevents notification spam (e.g., "5 new likes" instead of 5 separate pushes).
    """

    def __init__(self, window_seconds: float = 5.0):
        self.window_seconds = window_seconds
        self._groups: dict[str, CoalescedGroup] = {}

    def _group_key(self, notification: Notification) -> str | None:
        if not notification.collapse_key:
            return None
        return f"{notification.user_id}:{notification.collapse_key}"

    def add(self, notification: Notification) -> Notification | None:
        """Add a notification. Returns a merged notification if the window has expired,
        or None if the notification was absorbed into an active group.
        """
        key = self._group_key(notification)
        if key is None:
            # No collapse key - deliver immediately
            return notification

        now = time.monotonic()
        if key in self._groups:
            group = self._groups[key]
            if now - group.first_seen < self.window_seconds:
                group.notifications.append(notification)
                return None  # Absorbed into group
            else:
                # Window expired - flush the old group and start new
                result = group.merged_notification()
                self._groups[key] = CoalescedGroup(
                    collapse_key=notification.collapse_key,
                    user_id=notification.user_id,
                    notifications=[notification],
                )
                return result

        # New group
        self._groups[key] = CoalescedGroup(
            collapse_key=notification.collapse_key,
            user_id=notification.user_id,
            notifications=[notification],
        )
        return None  # Wait for window

    def flush_expired(self) -> list[Notification]:
        """Flush all groups whose window has expired."""
        now = time.monotonic()
        expired = []
        keys_to_remove = []
        for key, group in self._groups.items():
            if now - group.first_seen >= self.window_seconds:
                expired.append(group.merged_notification())
                keys_to_remove.append(key)
        for key in keys_to_remove:
            del self._groups[key]
        return expired

    def flush_all(self) -> list[Notification]:
        """Flush all pending groups regardless of window."""
        result = [group.merged_notification() for group in self._groups.values()]
        self._groups.clear()
        return result
