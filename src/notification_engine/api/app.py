"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI

from notification_engine._version import __version__
from notification_engine.analytics.tracker import AnalyticsTracker
from notification_engine.config import Settings
from notification_engine.delivery.feedback import FeedbackProcessor
from notification_engine.delivery.retry import RetryPolicy
from notification_engine.delivery.worker import DeliveryWorker
from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import Platform
from notification_engine.monitoring.dashboard import create_dashboard_routes
from notification_engine.monitoring.metrics import MetricsCollector
from notification_engine.providers.simulator import SimulatorProvider
from notification_engine.reliability.bulkhead import Bulkhead
from notification_engine.reliability.circuit_breaker import CircuitBreaker
from notification_engine.reliability.rate_limiter import TokenBucketRateLimiter
from notification_engine.routing.router import NotificationRouter
from notification_engine.store.db import NotificationDB
from notification_engine.store.repository import Repository


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application with all components wired up."""
    if settings is None:
        settings = Settings()

    app = FastAPI(title="Scalable Notification Engine", version=__version__)

    # Store
    db = NotificationDB(settings.db_path)
    repo = Repository(db)

    # Devices
    device_registry = DeviceRegistry(repo)

    # Metrics
    metrics = MetricsCollector()

    # Providers
    simulator = SimulatorProvider(
        failure_rate=settings.simulator_failure_rate,
        latency_ms=settings.simulator_latency_ms,
    )
    providers = {Platform.IOS: simulator, Platform.ANDROID: simulator}

    # Try to set up real providers if configured
    if settings.apns_key_path and settings.apns_key_id:
        try:
            from notification_engine.providers.apns import APNsProvider
            apns = APNsProvider(
                key_path=settings.apns_key_path, key_id=settings.apns_key_id,
                team_id=settings.apns_team_id, bundle_id=settings.apns_bundle_id,
                use_sandbox=settings.apns_use_sandbox,
            )
            providers[Platform.IOS] = apns
        except Exception:
            pass  # Fall back to simulator

    if settings.fcm_project_id and settings.fcm_service_account_path:
        try:
            from notification_engine.providers.fcm import FCMProvider
            fcm = FCMProvider(
                project_id=settings.fcm_project_id,
                service_account_path=settings.fcm_service_account_path,
            )
            providers[Platform.ANDROID] = fcm
        except Exception:
            pass  # Fall back to simulator

    # Routing
    router = NotificationRouter(device_registry, providers)

    # Reliability
    circuit_breakers = {}
    rate_limiters = {}
    bulkheads = {}
    for provider_name in {p.name for p in providers.values()}:
        circuit_breakers[provider_name] = CircuitBreaker(
            name=provider_name,
            failure_threshold=settings.circuit_breaker_failure_threshold,
            recovery_timeout=settings.circuit_breaker_recovery_timeout,
            success_threshold=settings.circuit_breaker_success_threshold,
        )
        rate_limiters[provider_name] = TokenBucketRateLimiter(
            tokens_per_second=settings.rate_limit_per_provider,
            burst_size=settings.rate_limit_burst,
        )
        bulkheads[provider_name] = Bulkhead(
            name=provider_name,
            max_concurrent=settings.bulkhead_max_concurrent,
        )

    # Delivery
    feedback_processor = FeedbackProcessor(device_registry, metrics)
    retry_policy = RetryPolicy(
        max_attempts=settings.retry_max_attempts,
        base_delay=settings.retry_base_delay,
        max_delay=settings.retry_max_delay,
    )
    worker = DeliveryWorker(
        router=router, repo=repo, feedback_processor=feedback_processor,
        metrics=metrics, circuit_breakers=circuit_breakers,
        rate_limiters=rate_limiters, bulkheads=bulkheads,
        retry_policy=retry_policy,
    )

    # Analytics
    tracker = AnalyticsTracker(repo)

    # Routes
    from notification_engine.api.routes import create_routes
    api_routes = create_routes(
        worker=worker, device_registry=device_registry, repo=repo,
        metrics=metrics, tracker=tracker, circuit_breakers=circuit_breakers,
        redis_url=settings.redis_url,
    )
    app.include_router(api_routes)
    app.include_router(create_dashboard_routes(metrics))

    return app
