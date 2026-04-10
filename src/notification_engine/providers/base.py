"""Abstract base class for push notification providers."""

from __future__ import annotations

import abc

from notification_engine.models import Notification, ProviderResult


class PushProvider(abc.ABC):
    """Base class for all push notification providers."""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Provider identifier (e.g., 'apns', 'fcm', 'simulator')."""

    @abc.abstractmethod
    async def send(self, token: str, notification: Notification) -> ProviderResult:
        """Send a push notification to a single device token."""

    async def close(self) -> None:
        """Clean up resources. Override if the provider holds connections."""
