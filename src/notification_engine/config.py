"""Application configuration via environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_prefix": "NOTIFY_"}

    # API
    host: str = "0.0.0.0"
    port: int = 8000

    # Redis (optional)
    redis_url: str = ""

    # Database
    db_path: str = "notifications.db"

    # APNs
    apns_key_path: str = ""
    apns_key_id: str = ""
    apns_team_id: str = ""
    apns_bundle_id: str = ""
    apns_use_sandbox: bool = True

    # FCM
    fcm_project_id: str = ""
    fcm_service_account_path: str = ""

    # Reliability
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_recovery_timeout: float = 30.0
    circuit_breaker_success_threshold: int = 2

    rate_limit_per_provider: float = 1000.0  # tokens/sec
    rate_limit_per_user: float = 10.0  # notifications/hour
    rate_limit_burst: int = 50

    bulkhead_max_concurrent: int = 100

    # Retry
    retry_max_attempts: int = 3
    retry_base_delay: float = 1.0
    retry_max_delay: float = 60.0

    # Coalescing
    coalesce_window_seconds: float = 5.0

    # Simulator
    simulator_failure_rate: float = 0.0
    simulator_latency_ms: float = 50.0

    @property
    def use_redis(self) -> bool:
        return bool(self.redis_url)


settings = Settings()
