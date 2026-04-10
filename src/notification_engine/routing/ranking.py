"""Priority ranking for notification processing order."""

from __future__ import annotations

from notification_engine.models import Notification, Priority

# Weight multipliers by priority level
PRIORITY_WEIGHTS = {
    Priority.CRITICAL: 1.0,
    Priority.HIGH: 0.8,
    Priority.NORMAL: 0.5,
    Priority.LOW: 0.3,
    Priority.BULK: 0.1,
}


def compute_priority_score(notification: Notification) -> float:
    """Compute a priority score for ordering. Higher = process first."""
    return PRIORITY_WEIGHTS.get(notification.priority, 0.5)


def is_critical(notification: Notification) -> bool:
    """Critical notifications bypass rate limits and quiet hours."""
    return notification.priority == Priority.CRITICAL
