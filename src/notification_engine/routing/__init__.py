"""Notification routing: platform routing, priority ranking, and coalescing."""

from notification_engine.routing.coalescer import NotificationCoalescer
from notification_engine.routing.router import NotificationRouter

__all__ = ["NotificationRouter", "NotificationCoalescer"]
