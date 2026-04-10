"""API route definitions."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from notification_engine.analytics.tracker import AnalyticsTracker
from notification_engine.delivery.worker import DeliveryWorker
from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import Notification, Platform, Priority, RichContent
from notification_engine.monitoring.health import check_health
from notification_engine.monitoring.metrics import MetricsCollector
from notification_engine.reliability.circuit_breaker import CircuitBreaker
from notification_engine.store.repository import Repository

# --- Request/Response models ---


class SendNotificationRequest(BaseModel):
    user_id: str
    title: str
    body: str
    priority: int = 3
    platform: str | None = None
    collapse_key: str | None = None
    image_url: str | None = None
    badge_count: int | None = None
    data: dict[str, str] | None = None


class RegisterDeviceRequest(BaseModel):
    user_id: str
    token: str
    platform: str  # "ios" or "android"
    app_version: str | None = None


class OpenEventRequest(BaseModel):
    notification_id: str
    device_token: str


# --- Route factory ---


def create_routes(
    worker: DeliveryWorker,
    device_registry: DeviceRegistry,
    repo: Repository,
    metrics: MetricsCollector,
    tracker: AnalyticsTracker,
    circuit_breakers: dict[str, CircuitBreaker] | None = None,
    redis_url: str = "",
) -> APIRouter:
    router = APIRouter()

    @router.post("/notify")
    async def send_notification(req: SendNotificationRequest):
        rich = None
        if req.image_url or req.badge_count:
            rich = RichContent(image_url=req.image_url, badge_count=req.badge_count)

        notification = Notification(
            user_id=req.user_id,
            title=req.title,
            body=req.body,
            priority=Priority(req.priority),
            platform_target=Platform(req.platform) if req.platform else None,
            rich_content=rich,
            collapse_key=req.collapse_key,
            data_payload=req.data or {},
        )

        repo.save_notification(notification)
        attempts = await worker.process_notification(notification)

        return {
            "notification_id": notification.id,
            "devices_targeted": len(attempts),
            "results": [
                {"device": a.device_token, "status": a.status.value, "provider": a.provider, "latency_ms": a.latency_ms}
                for a in attempts
            ],
        }

    @router.post("/devices")
    async def register_device(req: RegisterDeviceRequest):
        platform = Platform(req.platform)
        device = device_registry.register(req.user_id, req.token, platform, req.app_version)
        return {"status": "registered", "user_id": device.user_id, "token": device.token, "platform": device.platform.value}

    @router.get("/notifications/{notification_id}")
    async def get_notification_status(notification_id: str):
        notification = repo.get_notification(notification_id)
        if notification is None:
            raise HTTPException(status_code=404, detail="Notification not found")
        attempts = repo.get_attempts_for_notification(notification_id)
        return {
            "notification": {"id": notification.id, "user_id": notification.user_id, "title": notification.title},
            "attempts": [
                {"device": a.device_token, "provider": a.provider, "status": a.status.value,
                 "attempt_number": a.attempt_number, "error": a.error, "latency_ms": a.latency_ms}
                for a in attempts
            ],
        }

    @router.post("/track/open")
    async def track_open(req: OpenEventRequest):
        tracker.record_open(req.notification_id, req.device_token)
        return {"status": "recorded"}

    @router.get("/stats")
    async def get_stats():
        snapshot = metrics.snapshot()
        open_rate = tracker.get_open_rate()
        db_stats = repo.get_delivery_stats()
        return {"metrics": snapshot, "open_rate": open_rate, "database": db_stats}

    @router.get("/health")
    async def health():
        return check_health(circuit_breakers, redis_url)

    return router
