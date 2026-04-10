"""Health check endpoint reporting system component status."""

from __future__ import annotations

from notification_engine.reliability.circuit_breaker import CircuitBreaker


def check_health(
    circuit_breakers: dict[str, CircuitBreaker] | None = None,
    redis_url: str = "",
) -> dict:
    """Run health checks and return status report."""
    checks = {}

    # Circuit breaker status
    if circuit_breakers:
        for name, cb in circuit_breakers.items():
            checks[f"circuit_breaker_{name}"] = {
                "status": "healthy" if cb.state.value != "open" else "degraded",
                "state": cb.state.value,
            }

    # Redis connectivity
    if redis_url:
        try:
            import redis as redis_lib
            r = redis_lib.from_url(redis_url)
            r.ping()
            checks["redis"] = {"status": "healthy"}
        except Exception as e:
            checks["redis"] = {"status": "unhealthy", "error": str(e)}
    else:
        checks["redis"] = {"status": "not_configured", "note": "Using in-memory queue"}

    overall = "healthy"
    if any(c.get("status") == "unhealthy" for c in checks.values()):
        overall = "unhealthy"
    elif any(c.get("status") == "degraded" for c in checks.values()):
        overall = "degraded"

    return {"status": overall, "checks": checks}
