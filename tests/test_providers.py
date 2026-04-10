"""Tests for push notification providers."""

import pytest

from notification_engine.models import Notification
from notification_engine.providers.simulator import SimulatorProvider


@pytest.mark.asyncio
async def test_simulator_success():
    sim = SimulatorProvider(failure_rate=0.0, latency_ms=1.0)
    n = Notification(user_id="u1", title="Test", body="Hello")
    result = await sim.send("token-1", n)
    assert result.success
    assert result.provider_message_id is not None


@pytest.mark.asyncio
async def test_simulator_logs_delivery():
    sim = SimulatorProvider(failure_rate=0.0, latency_ms=1.0)
    n = Notification(user_id="u1", title="Test", body="Hello")
    await sim.send("token-1", n)
    assert len(sim.delivery_log) == 1
    assert sim.delivery_log[0]["status"] == "sent"


@pytest.mark.asyncio
async def test_simulator_guaranteed_failure():
    sim = SimulatorProvider(failure_rate=1.0, latency_ms=1.0)
    n = Notification(user_id="u1", title="Test", body="Hello")
    result = await sim.send("token-1", n)
    assert not result.success
    assert result.error is not None


@pytest.mark.asyncio
async def test_simulator_name():
    sim = SimulatorProvider()
    assert sim.name == "simulator"


@pytest.mark.asyncio
async def test_simulator_no_log():
    sim = SimulatorProvider(failure_rate=0.0, latency_ms=1.0, log_deliveries=False)
    n = Notification(user_id="u1", title="T", body="B")
    await sim.send("tok1", n)
    assert len(sim.delivery_log) == 0
