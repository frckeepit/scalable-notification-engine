"""Tests for notification routing and coalescing."""

import time

from notification_engine.models import Notification, Platform, Priority
from notification_engine.routing.coalescer import NotificationCoalescer
from notification_engine.routing.ranking import compute_priority_score, is_critical
from notification_engine.routing.router import NotificationRouter


def test_route_to_all_devices(device_registry, registered_user, simulator):
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}
    router = NotificationRouter(device_registry, providers)
    n = Notification(user_id="user1", title="T", body="B")
    tasks = router.route(n)
    assert len(tasks) == 2


def test_route_ios_only(device_registry, registered_user, simulator):
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}
    router = NotificationRouter(device_registry, providers)
    n = Notification(user_id="user1", title="T", body="B", platform_target=Platform.IOS)
    tasks = router.route(n)
    assert len(tasks) == 1
    assert tasks[0].device.platform == Platform.IOS


def test_route_no_devices(device_registry, simulator):
    providers = {Platform.IOS: simulator}
    router = NotificationRouter(device_registry, providers)
    n = Notification(user_id="nonexistent", title="T", body="B")
    tasks = router.route(n)
    assert len(tasks) == 0


def test_priority_score():
    critical = Notification(user_id="u", title="T", body="B", priority=Priority.CRITICAL)
    low = Notification(user_id="u", title="T", body="B", priority=Priority.LOW)
    assert compute_priority_score(critical) > compute_priority_score(low)


def test_is_critical():
    n = Notification(user_id="u", title="T", body="B", priority=Priority.CRITICAL)
    assert is_critical(n)
    n2 = Notification(user_id="u", title="T", body="B", priority=Priority.NORMAL)
    assert not is_critical(n2)


def test_coalescer_no_collapse_key():
    c = NotificationCoalescer(window_seconds=5.0)
    n = Notification(user_id="u1", title="T", body="B")
    result = c.add(n)
    assert result is not None  # Delivered immediately


def test_coalescer_groups_by_key():
    c = NotificationCoalescer(window_seconds=10.0)
    n1 = Notification(user_id="u1", title="Like 1", body="B", collapse_key="likes")
    n2 = Notification(user_id="u1", title="Like 2", body="B", collapse_key="likes")
    result1 = c.add(n1)
    result2 = c.add(n2)
    assert result1 is None  # Absorbed
    assert result2 is None  # Absorbed


def test_coalescer_flush_expired():
    c = NotificationCoalescer(window_seconds=0.05)
    n = Notification(user_id="u1", title="Like", body="B", collapse_key="likes")
    c.add(n)
    time.sleep(0.06)
    flushed = c.flush_expired()
    assert len(flushed) == 1


def test_coalescer_merged_body():
    c = NotificationCoalescer(window_seconds=0.05)
    for i in range(3):
        c.add(Notification(user_id="u1", title=f"Like {i}", body="B", collapse_key="likes"))
    time.sleep(0.06)
    flushed = c.flush_expired()
    assert len(flushed) == 1
    assert "3 new notifications" in flushed[0].body
