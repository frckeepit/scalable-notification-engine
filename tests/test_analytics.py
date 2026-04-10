"""Tests for analytics tracking."""

from notification_engine.analytics.reports import format_report_text, generate_delivery_report
from notification_engine.analytics.tracker import AnalyticsTracker
from notification_engine.models import DeliveryAttempt, DeliveryStatus, Notification
from notification_engine.monitoring.metrics import MetricsCollector


def test_record_open(repo):
    n = Notification(user_id="u1", title="T", body="B")
    repo.save_notification(n)
    attempt = DeliveryAttempt(notification_id=n.id, device_token="tok1", provider="sim", status=DeliveryStatus.SENT)
    repo.record_attempt(attempt)

    tracker = AnalyticsTracker(repo)
    tracker.record_open(n.id, "tok1")

    attempts = repo.get_attempts_for_notification(n.id)
    assert attempts[0].status == DeliveryStatus.OPENED


def test_open_rate(repo):
    n = Notification(user_id="u1", title="T", body="B")
    repo.save_notification(n)
    repo.record_attempt(DeliveryAttempt(notification_id=n.id, device_token="t1", provider="sim", status=DeliveryStatus.SENT))
    repo.record_attempt(DeliveryAttempt(notification_id=n.id, device_token="t2", provider="sim", status=DeliveryStatus.OPENED))

    tracker = AnalyticsTracker(repo)
    rate = tracker.get_open_rate()
    assert rate["total_sent"] == 2
    assert rate["total_opened"] == 1
    assert rate["open_rate"] == 0.5


def test_generate_report():
    metrics = MetricsCollector()
    metrics.record_delivery("simulator", success=True, latency_ms=50.0)
    metrics.record_delivery("simulator", success=True, latency_ms=100.0)
    metrics.record_delivery("simulator", success=False)

    report = generate_delivery_report(metrics)
    assert report["summary"]["total_processed"] == 3
    assert report["summary"]["total_sent"] == 2
    assert report["summary"]["success_rate"] > 0.6


def test_format_report_text():
    metrics = MetricsCollector()
    metrics.record_delivery("simulator", success=True, latency_ms=50.0)
    report = generate_delivery_report(metrics)
    text = format_report_text(report)
    assert "Delivery Report" in text
    assert "Success rate" in text
