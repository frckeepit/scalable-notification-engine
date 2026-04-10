"""Shared test fixtures."""

import pytest

from notification_engine.devices.registry import DeviceRegistry
from notification_engine.models import Platform
from notification_engine.monitoring.metrics import MetricsCollector
from notification_engine.providers.simulator import SimulatorProvider
from notification_engine.store.db import NotificationDB
from notification_engine.store.repository import Repository


@pytest.fixture
def db():
    return NotificationDB(":memory:")


@pytest.fixture
def repo(db):
    return Repository(db)


@pytest.fixture
def device_registry(repo):
    return DeviceRegistry(repo)


@pytest.fixture
def simulator():
    return SimulatorProvider(failure_rate=0.0, latency_ms=1.0)


@pytest.fixture
def failing_simulator():
    return SimulatorProvider(failure_rate=1.0, latency_ms=1.0)


@pytest.fixture
def metrics():
    return MetricsCollector()


@pytest.fixture
def registered_user(device_registry):
    """Register a user with both iOS and Android devices."""
    device_registry.register("user1", "ios-token-1", Platform.IOS)
    device_registry.register("user1", "android-token-1", Platform.ANDROID)
    return "user1"
