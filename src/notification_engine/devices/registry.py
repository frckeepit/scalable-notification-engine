"""Device token registry - maps users to their registered devices."""

from __future__ import annotations

from notification_engine.models import DeviceToken, Platform
from notification_engine.store.repository import Repository


class DeviceRegistry:
    def __init__(self, repo: Repository):
        self.repo = repo

    def register(self, user_id: str, token: str, platform: Platform, app_version: str | None = None) -> DeviceToken:
        device = DeviceToken(user_id=user_id, token=token, platform=platform, app_version=app_version)
        self.repo.register_device(device)
        return device

    def get_devices(self, user_id: str, platform: Platform | None = None) -> list[DeviceToken]:
        return self.repo.get_active_devices(user_id, platform)

    def deactivate(self, token: str) -> None:
        self.repo.deactivate_token(token)

    def fan_out(self, user_id: str, platform_target: Platform | None = None) -> list[DeviceToken]:
        """Get all target devices for a notification. Fan-out: one user -> many devices."""
        return self.get_devices(user_id, platform_target)
