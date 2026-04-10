"""Core domain models for the notification engine."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class Platform(str, enum.Enum):
    IOS = "ios"
    ANDROID = "android"


class Priority(int, enum.Enum):
    CRITICAL = 1
    HIGH = 2
    NORMAL = 3
    LOW = 4
    BULK = 5


class DeliveryStatus(str, enum.Enum):
    PENDING = "pending"
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    FAILED = "failed"


class RichContent(BaseModel):
    image_url: str | None = None
    action_buttons: list[dict[str, str]] = Field(default_factory=list)
    badge_count: int | None = None
    sound: str | None = None
    category: str | None = None


class Notification(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    body: str
    priority: Priority = Priority.NORMAL
    platform_target: Platform | None = None  # None = all platforms
    rich_content: RichContent | None = None
    data_payload: dict[str, str] = Field(default_factory=dict)
    collapse_key: str | None = None
    ttl_seconds: int = 86400  # 24 hours default
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DeviceToken(BaseModel):
    user_id: str
    token: str
    platform: Platform
    app_version: str | None = None
    is_active: bool = True
    registered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_seen: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DeliveryAttempt(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    notification_id: str
    device_token: str
    provider: str  # "apns", "fcm", "simulator"
    status: DeliveryStatus = DeliveryStatus.PENDING
    attempt_number: int = 1
    provider_message_id: str | None = None
    error: str | None = None
    latency_ms: float | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProviderResult(BaseModel):
    success: bool
    provider_message_id: str | None = None
    error: str | None = None
    retry_after: float | None = None  # seconds
    should_invalidate_token: bool = False
