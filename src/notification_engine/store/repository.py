"""CRUD operations for notifications, devices, and delivery attempts."""

from __future__ import annotations

import json

from notification_engine.models import (
    DeliveryAttempt,
    DeliveryStatus,
    DeviceToken,
    Notification,
    Platform,
    Priority,
)
from notification_engine.store.db import NotificationDB


class Repository:
    def __init__(self, db: NotificationDB):
        self.db = db

    # --- Notifications ---

    def save_notification(self, n: Notification) -> None:
        cols = "id, user_id, title, body, priority, platform_target, collapse_key, ttl_seconds, data_payload, created_at"
        self.db.conn.execute(
            f"INSERT INTO notifications ({cols}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (n.id, n.user_id, n.title, n.body, n.priority.value,
             n.platform_target.value if n.platform_target else None,
             n.collapse_key, n.ttl_seconds, json.dumps(n.data_payload), n.created_at.isoformat()),
        )
        self.db.conn.commit()

    def get_notification(self, notification_id: str) -> Notification | None:
        row = self.db.conn.execute("SELECT * FROM notifications WHERE id = ?", (notification_id,)).fetchone()
        if row is None:
            return None
        return Notification(
            id=row["id"], user_id=row["user_id"], title=row["title"], body=row["body"],
            priority=Priority(row["priority"]),
            platform_target=Platform(row["platform_target"]) if row["platform_target"] else None,
            collapse_key=row["collapse_key"], ttl_seconds=row["ttl_seconds"],
            data_payload=json.loads(row["data_payload"]),
        )

    # --- Devices ---

    def register_device(self, device: DeviceToken) -> None:
        self.db.conn.execute(
            "INSERT OR REPLACE INTO devices (user_id, token, platform, app_version, is_active, registered_at, last_seen) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (device.user_id, device.token, device.platform.value, device.app_version,
             1 if device.is_active else 0, device.registered_at.isoformat(), device.last_seen.isoformat()),
        )
        self.db.conn.commit()

    def get_active_devices(self, user_id: str, platform: Platform | None = None) -> list[DeviceToken]:
        if platform:
            rows = self.db.conn.execute(
                "SELECT * FROM devices WHERE user_id = ? AND is_active = 1 AND platform = ?",
                (user_id, platform.value),
            ).fetchall()
        else:
            rows = self.db.conn.execute(
                "SELECT * FROM devices WHERE user_id = ? AND is_active = 1", (user_id,)
            ).fetchall()
        return [
            DeviceToken(
                user_id=r["user_id"], token=r["token"], platform=Platform(r["platform"]),
                app_version=r["app_version"], is_active=bool(r["is_active"]),
            )
            for r in rows
        ]

    def deactivate_token(self, token: str) -> None:
        self.db.conn.execute("UPDATE devices SET is_active = 0 WHERE token = ?", (token,))
        self.db.conn.commit()

    # --- Delivery Attempts ---

    def record_attempt(self, attempt: DeliveryAttempt) -> None:
        self.db.conn.execute(
            "INSERT INTO delivery_attempts (id, notification_id, device_token, provider, status, attempt_number, "
            "provider_message_id, error, latency_ms, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (attempt.id, attempt.notification_id, attempt.device_token, attempt.provider,
             attempt.status.value, attempt.attempt_number, attempt.provider_message_id,
             attempt.error, attempt.latency_ms, attempt.timestamp.isoformat()),
        )
        self.db.conn.commit()

    def update_attempt_status(self, attempt_id: str, status: DeliveryStatus, error: str | None = None) -> None:
        self.db.conn.execute(
            "UPDATE delivery_attempts SET status = ?, error = ? WHERE id = ?",
            (status.value, error, attempt_id),
        )
        self.db.conn.commit()

    def get_attempts_for_notification(self, notification_id: str) -> list[DeliveryAttempt]:
        rows = self.db.conn.execute(
            "SELECT * FROM delivery_attempts WHERE notification_id = ? ORDER BY timestamp", (notification_id,)
        ).fetchall()
        return [
            DeliveryAttempt(
                id=r["id"], notification_id=r["notification_id"], device_token=r["device_token"],
                provider=r["provider"], status=DeliveryStatus(r["status"]),
                attempt_number=r["attempt_number"], provider_message_id=r["provider_message_id"],
                error=r["error"], latency_ms=r["latency_ms"],
            )
            for r in rows
        ]

    def get_delivery_stats(self) -> dict:
        total = self.db.conn.execute("SELECT COUNT(*) FROM delivery_attempts").fetchone()[0]
        by_status = {}
        for row in self.db.conn.execute("SELECT status, COUNT(*) as cnt FROM delivery_attempts GROUP BY status").fetchall():
            by_status[row["status"]] = row["cnt"]
        by_provider = {}
        for row in self.db.conn.execute("SELECT provider, COUNT(*) as cnt FROM delivery_attempts GROUP BY provider").fetchall():
            by_provider[row["provider"]] = row["cnt"]
        return {"total_attempts": total, "by_status": by_status, "by_provider": by_provider}
