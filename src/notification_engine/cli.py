"""CLI entry point for the notification engine."""

from __future__ import annotations

import asyncio

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(name="notify", help="Scalable mobile push notification engine")
console = Console()


@app.command()
def start(host: str = "0.0.0.0", port: int = 8000):
    """Start the notification engine API server."""
    import uvicorn

    from notification_engine.api.app import create_app
    from notification_engine.config import Settings

    settings = Settings()
    settings.host = host
    settings.port = port
    application = create_app(settings)

    console.print(f"[bold]Starting Notification Engine on {host}:{port}[/]")
    uvicorn.run(application, host=host, port=port)


@app.command()
def send(
    user: str = typer.Option(..., "--user", help="Target user ID"),
    title: str = typer.Option(..., "--title", help="Notification title"),
    body: str = typer.Option(..., "--body", help="Notification body"),
    priority: int = typer.Option(3, "--priority", help="Priority 1-5 (1=critical)"),
    platform: str = typer.Option(None, "--platform", help="Target platform: ios, android, or omit for all"),
):
    """Send a single push notification."""
    from notification_engine.config import Settings
    from notification_engine.delivery.feedback import FeedbackProcessor
    from notification_engine.delivery.worker import DeliveryWorker
    from notification_engine.devices.registry import DeviceRegistry
    from notification_engine.models import Notification, Platform, Priority
    from notification_engine.monitoring.metrics import MetricsCollector
    from notification_engine.providers.simulator import SimulatorProvider
    from notification_engine.routing.router import NotificationRouter
    from notification_engine.store.db import NotificationDB
    from notification_engine.store.repository import Repository

    settings = Settings()
    db = NotificationDB(settings.db_path)
    repo = Repository(db)
    device_registry = DeviceRegistry(repo)
    metrics = MetricsCollector()

    simulator = SimulatorProvider(latency_ms=settings.simulator_latency_ms)
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}

    router = NotificationRouter(device_registry, providers)
    feedback = FeedbackProcessor(device_registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    notification = Notification(
        user_id=user, title=title, body=body,
        priority=Priority(priority),
        platform_target=Platform(platform) if platform else None,
    )
    repo.save_notification(notification)

    attempts = asyncio.run(worker.process_notification(notification))

    if not attempts:
        console.print("[yellow]No devices found for this user. Register a device first.[/]")
        return

    table = Table(title="Delivery Results")
    table.add_column("Device Token")
    table.add_column("Provider")
    table.add_column("Status")
    table.add_column("Latency (ms)")

    for a in attempts:
        color = "green" if a.status.value == "sent" else "red"
        table.add_row(a.device_token, a.provider, f"[{color}]{a.status.value}[/]", f"{a.latency_ms:.0f}" if a.latency_ms else "-")

    console.print(table)


@app.command("register")
def register_device(
    user: str = typer.Option(..., "--user", help="User ID"),
    token: str = typer.Option(..., "--token", help="Device token"),
    platform: str = typer.Option(..., "--platform", help="Platform: ios or android"),
    app_version: str = typer.Option(None, "--app-version", help="App version string"),
):
    """Register a device token for push notifications."""
    from notification_engine.config import Settings
    from notification_engine.devices.registry import DeviceRegistry
    from notification_engine.models import Platform
    from notification_engine.store.db import NotificationDB
    from notification_engine.store.repository import Repository

    settings = Settings()
    db = NotificationDB(settings.db_path)
    repo = Repository(db)
    registry = DeviceRegistry(repo)

    device = registry.register(user, token, Platform(platform), app_version)
    console.print(f"[green]Registered device:[/] user={device.user_id} token={device.token} platform={device.platform.value}")


@app.command()
def status(notification_id: str = typer.Argument(..., help="Notification ID to check")):
    """Check delivery status for a notification."""
    from notification_engine.config import Settings
    from notification_engine.store.db import NotificationDB
    from notification_engine.store.repository import Repository

    settings = Settings()
    db = NotificationDB(settings.db_path)
    repo = Repository(db)

    notification = repo.get_notification(notification_id)
    if notification is None:
        console.print(f"[red]Notification {notification_id} not found[/]")
        raise typer.Exit(1)

    attempts = repo.get_attempts_for_notification(notification_id)
    console.print(f"[bold]Notification:[/] {notification.title}")
    console.print(f"User: {notification.user_id}  Priority: {notification.priority.name}")

    if not attempts:
        console.print("[yellow]No delivery attempts recorded[/]")
        return

    table = Table(title="Delivery Attempts")
    table.add_column("Device")
    table.add_column("Provider")
    table.add_column("Status")
    table.add_column("Attempt #")
    table.add_column("Error")
    table.add_column("Latency")

    for a in attempts:
        color = "green" if a.status.value == "sent" else "red" if a.status.value == "failed" else "yellow"
        table.add_row(
            a.device_token[:20], a.provider, f"[{color}]{a.status.value}[/]",
            str(a.attempt_number), a.error or "-", f"{a.latency_ms:.0f}ms" if a.latency_ms else "-",
        )

    console.print(table)


@app.command()
def stats():
    """Print delivery statistics."""
    from notification_engine.config import Settings
    from notification_engine.store.db import NotificationDB
    from notification_engine.store.repository import Repository

    settings = Settings()
    db = NotificationDB(settings.db_path)
    repo = Repository(db)

    db_stats = repo.get_delivery_stats()
    console.print("[bold]Delivery Statistics[/]")
    console.print(f"Total attempts: {db_stats['total_attempts']}")
    if db_stats["by_status"]:
        console.print("By status:")
        for status, count in db_stats["by_status"].items():
            console.print(f"  {status}: {count}")
    if db_stats["by_provider"]:
        console.print("By provider:")
        for provider, count in db_stats["by_provider"].items():
            console.print(f"  {provider}: {count}")


@app.command("load-test")
def load_test(
    users: int = typer.Option(100, "--users", help="Number of simulated users"),
    rate: int = typer.Option(50, "--rate", help="Notifications per second"),
    duration: int = typer.Option(10, "--duration", help="Test duration in seconds"),
):
    """Run a load test with simulated devices and notifications."""
    import random
    import time

    from notification_engine.delivery.feedback import FeedbackProcessor
    from notification_engine.delivery.worker import DeliveryWorker
    from notification_engine.devices.registry import DeviceRegistry
    from notification_engine.models import Notification, Platform, Priority
    from notification_engine.monitoring.metrics import MetricsCollector
    from notification_engine.providers.simulator import SimulatorProvider
    from notification_engine.routing.router import NotificationRouter
    from notification_engine.store.db import NotificationDB
    from notification_engine.store.repository import Repository

    db = NotificationDB(":memory:")
    repo = Repository(db)
    device_registry = DeviceRegistry(repo)
    metrics = MetricsCollector()

    simulator = SimulatorProvider(failure_rate=0.05, latency_ms=30.0, log_deliveries=False)
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}

    router = NotificationRouter(device_registry, providers)
    feedback = FeedbackProcessor(device_registry, metrics)
    worker = DeliveryWorker(router=router, repo=repo, feedback_processor=feedback, metrics=metrics)

    console.print(f"[bold]Registering {users} users with devices...[/]")
    for i in range(users):
        platform = Platform.IOS if i % 2 == 0 else Platform.ANDROID
        device_registry.register(f"user-{i}", f"token-{i}-primary", platform)
        if random.random() < 0.3:
            other = Platform.ANDROID if platform == Platform.IOS else Platform.IOS
            device_registry.register(f"user-{i}", f"token-{i}-secondary", other)

    total_notifications = rate * duration
    console.print(f"[bold]Sending {total_notifications} notifications over {duration}s...[/]")

    start = time.monotonic()
    sent = 0

    async def run_load():
        nonlocal sent
        for i in range(total_notifications):
            user_id = f"user-{random.randint(0, users - 1)}"
            priority = random.choices([1, 2, 3, 4, 5], weights=[5, 10, 50, 25, 10])[0]
            n = Notification(user_id=user_id, title=f"Test {i}", body="Load test notification", priority=Priority(priority))
            repo.save_notification(n)
            await worker.process_notification(n)
            sent += 1

    asyncio.run(run_load())
    elapsed = time.monotonic() - start

    snapshot = metrics.snapshot()
    console.print("\n[bold]Load Test Results[/]")
    console.print(f"Duration: {elapsed:.1f}s")
    console.print(f"Notifications sent: {sent}")
    console.print(f"Throughput: {sent / elapsed:.0f} notifications/sec")
    console.print(f"Deliveries: {snapshot['total_sent']} sent, {snapshot['total_failed']} failed")
    if snapshot["latency"]["p50"] is not None:
        p50 = snapshot['latency']['p50']
        p95 = snapshot['latency']['p95']
        p99 = snapshot['latency']['p99']
        console.print(f"Latency: p50={p50:.0f}ms p95={p95:.0f}ms p99={p99:.0f}ms")


if __name__ == "__main__":
    app()
