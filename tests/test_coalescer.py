"""Tests for notification coalescing."""

import time

from notification_engine.models import Notification
from notification_engine.routing.coalescer import NotificationCoalescer


def test_single_notification_with_key():
    c = NotificationCoalescer(window_seconds=10.0)
    n = Notification(user_id="u1", title="Like", body="B", collapse_key="likes")
    result = c.add(n)
    assert result is None  # Waiting in window


def test_flush_all():
    c = NotificationCoalescer(window_seconds=10.0)
    c.add(Notification(user_id="u1", title="L1", body="B", collapse_key="likes"))
    c.add(Notification(user_id="u1", title="L2", body="B", collapse_key="likes"))
    flushed = c.flush_all()
    assert len(flushed) == 1
    assert "2 new notifications" in flushed[0].body


def test_different_users_separate_groups():
    c = NotificationCoalescer(window_seconds=10.0)
    c.add(Notification(user_id="u1", title="L", body="B", collapse_key="likes"))
    c.add(Notification(user_id="u2", title="L", body="B", collapse_key="likes"))
    flushed = c.flush_all()
    assert len(flushed) == 2


def test_different_keys_separate_groups():
    c = NotificationCoalescer(window_seconds=10.0)
    c.add(Notification(user_id="u1", title="L", body="B", collapse_key="likes"))
    c.add(Notification(user_id="u1", title="C", body="B", collapse_key="comments"))
    flushed = c.flush_all()
    assert len(flushed) == 2


def test_window_expiry_triggers_new_group():
    c = NotificationCoalescer(window_seconds=0.05)
    c.add(Notification(user_id="u1", title="L1", body="B", collapse_key="likes"))
    time.sleep(0.06)
    result = c.add(Notification(user_id="u1", title="L2", body="B", collapse_key="likes"))
    # The old group gets flushed, returns it
    assert result is not None
    assert result.title == "L1"  # Single item, returns as-is
