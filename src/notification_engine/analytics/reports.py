"""Delivery analytics reports: success rates, latency percentiles, platform breakdown."""

from __future__ import annotations

from notification_engine.monitoring.metrics import MetricsCollector


def generate_delivery_report(metrics: MetricsCollector) -> dict:
    """Generate a comprehensive delivery analytics report."""
    snapshot = metrics.snapshot()

    total = snapshot["total_sent"] + snapshot["total_failed"]
    success_rate = snapshot["total_sent"] / total if total > 0 else 0.0

    return {
        "summary": {
            "total_processed": total,
            "total_sent": snapshot["total_sent"],
            "total_failed": snapshot["total_failed"],
            "success_rate": round(success_rate, 4),
            "tokens_invalidated": snapshot["tokens_invalidated"],
        },
        "by_provider": snapshot["by_provider"],
        "latency": snapshot["latency"],
    }


def format_report_text(report: dict) -> str:
    """Format a delivery report as readable text."""
    lines = ["Delivery Report", "=" * 40]

    s = report["summary"]
    lines.append(f"Total processed: {s['total_processed']}")
    lines.append(f"Sent: {s['total_sent']}  Failed: {s['total_failed']}")
    lines.append(f"Success rate: {s['success_rate']:.1%}")
    lines.append(f"Tokens invalidated: {s['tokens_invalidated']}")

    if report["by_provider"]:
        lines.append("")
        lines.append("By Provider:")
        for provider, counts in report["by_provider"].items():
            lines.append(f"  {provider}: {counts['sent']} sent, {counts['failed']} failed")

    lat = report["latency"]
    if lat["p50"] is not None:
        lines.append("")
        lines.append("Latency (ms):")
        lines.append(f"  p50={lat['p50']:.0f}  p95={lat['p95']:.0f}  p99={lat['p99']:.0f}")

    return "\n".join(lines)
