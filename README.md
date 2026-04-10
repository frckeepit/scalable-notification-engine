# Scalable Notification Engine

A scalable, event-driven mobile push notification system with production reliability patterns. Reference implementation demonstrating the architecture behind delivering push notifications at consumer scale to iOS and Android devices.

## Features

- **Multi-platform delivery** - APNs (iOS) and FCM (Android) with automatic device fan-out
- **Priority routing** - 5 priority levels with critical notifications bypassing rate limits
- **Notification coalescing** - Batch similar notifications within a time window
- **Circuit breakers** - Per-provider fault isolation (APNs outage won't block Android)
- **Rate limiting** - Token bucket algorithm at provider and per-user levels
- **Retry with backoff** - Exponential backoff with jitter, respects Retry-After headers
- **Bulkhead isolation** - Concurrency limits prevent slow providers from starving others
- **Real-time dashboard** - SSE-powered live metrics with iOS/Android split view
- **Device registry** - Multi-device support with automatic token invalidation
- **Analytics** - Open rate tracking, delivery reports, latency percentiles

## Quick Start

```bash
pip install -e "."

# Register a device
notify register --user user1 --token device-abc --platform ios

# Send a notification
notify send --user user1 --title "Hello" --body "World"

# Check delivery status
notify stats
```

## Architecture

```
HTTP POST --> API (FastAPI) --> Queue (Redis Streams / in-memory)
  --> Router (priority + platform) --> Fan-out per device
  --> Workers --> APNs Provider (iOS) / FCM Provider (Android)
  --> Circuit Breaker + Rate Limiter + Retry
  --> Delivery Store (SQLite) --> Analytics + Dashboard (SSE)
```

## Docker

```bash
docker compose up
# API at http://localhost:8000
# Dashboard at http://localhost:8000/dashboard
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /notify | Send a push notification |
| POST | /devices | Register a device token |
| GET | /notifications/{id} | Check delivery status |
| POST | /track/open | Record notification open event |
| GET | /stats | Delivery statistics |
| GET | /health | System health check |
| GET | /dashboard | Live metrics dashboard |

## Configuration

All settings via environment variables with `NOTIFY_` prefix:

| Variable | Default | Description |
|----------|---------|-------------|
| NOTIFY_REDIS_URL | "" | Redis URL (empty = in-memory queue) |
| NOTIFY_DB_PATH | notifications.db | SQLite database path |
| NOTIFY_APNS_KEY_PATH | "" | APNs auth key (.p8 file) |
| NOTIFY_APNS_KEY_ID | "" | APNs key ID |
| NOTIFY_APNS_TEAM_ID | "" | Apple team ID |
| NOTIFY_APNS_BUNDLE_ID | "" | iOS app bundle ID |
| NOTIFY_FCM_PROJECT_ID | "" | Firebase project ID |
| NOTIFY_FCM_SERVICE_ACCOUNT_PATH | "" | FCM service account JSON |
| NOTIFY_SIMULATOR_FAILURE_RATE | 0.0 | Simulated failure rate (0-1) |
| NOTIFY_SIMULATOR_LATENCY_MS | 50 | Simulated latency |

When APNs/FCM credentials are not configured, the engine falls back to a local simulator that logs deliveries.

## Load Testing

```bash
notify load-test --users 1000 --rate 100 --duration 30
```

## License

MIT
