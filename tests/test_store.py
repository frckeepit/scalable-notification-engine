"""Tests for SQLite store and repository."""

from notification_engine.models import DeliveryAttempt, DeliveryStatus, Notification, Platform, Priority


def test_save_and_get_notification(repo):
    n = Notification(user_id="u1", title="Test", body="Body", priority=Priority.HIGH)
    repo.save_notification(n)
    result = repo.get_notification(n.id)
    assert result is not None
    assert result.title == "Test"
    assert result.priority == Priority.HIGH


def test_get_notification_not_found(repo):
    assert repo.get_notification("nonexistent") is None


def test_register_and_get_devices(repo):
    from notification_engine.models import DeviceToken
    d = DeviceToken(user_id="u1", token="tok1", platform=Platform.IOS)
    repo.register_device(d)
    devices = repo.get_active_devices("u1")
    assert len(devices) == 1
    assert devices[0].token == "tok1"
    assert devices[0].platform == Platform.IOS


def test_deactivate_token(repo):
    from notification_engine.models import DeviceToken
    d = DeviceToken(user_id="u1", token="tok1", platform=Platform.IOS)
    repo.register_device(d)
    repo.deactivate_token("tok1")
    devices = repo.get_active_devices("u1")
    assert len(devices) == 0


def test_get_devices_by_platform(repo):
    from notification_engine.models import DeviceToken
    repo.register_device(DeviceToken(user_id="u1", token="ios1", platform=Platform.IOS))
    repo.register_device(DeviceToken(user_id="u1", token="and1", platform=Platform.ANDROID))
    ios_devices = repo.get_active_devices("u1", Platform.IOS)
    assert len(ios_devices) == 1
    assert ios_devices[0].platform == Platform.IOS


def test_record_and_get_attempts(repo):
    n = Notification(user_id="u1", title="T", body="B")
    repo.save_notification(n)
    attempt = DeliveryAttempt(
        notification_id=n.id, device_token="tok1", provider="simulator",
        status=DeliveryStatus.SENT, latency_ms=50.0,
    )
    repo.record_attempt(attempt)
    attempts = repo.get_attempts_for_notification(n.id)
    assert len(attempts) == 1
    assert attempts[0].status == DeliveryStatus.SENT


def test_delivery_stats(repo):
    n = Notification(user_id="u1", title="T", body="B")
    repo.save_notification(n)
    repo.record_attempt(DeliveryAttempt(notification_id=n.id, device_token="t1", provider="simulator", status=DeliveryStatus.SENT))
    repo.record_attempt(DeliveryAttempt(notification_id=n.id, device_token="t2", provider="simulator", status=DeliveryStatus.FAILED))
    stats = repo.get_delivery_stats()
    assert stats["total_attempts"] == 2
    assert stats["by_status"]["sent"] == 1
    assert stats["by_status"]["failed"] == 1
