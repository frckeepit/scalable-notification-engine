"""Tests for retry policy."""

import pytest

from notification_engine.delivery.retry import RetryPolicy, send_with_retry
from notification_engine.models import Notification, ProviderResult
from notification_engine.providers.base import PushProvider


class MockProvider(PushProvider):
    """Provider that fails N times then succeeds."""

    def __init__(self, fail_count: int = 0):
        self.fail_count = fail_count
        self.attempts = 0

    @property
    def name(self) -> str:
        return "mock"

    async def send(self, token, notification) -> ProviderResult:
        self.attempts += 1
        if self.attempts <= self.fail_count:
            return ProviderResult(success=False, error="transient error")
        return ProviderResult(success=True, provider_message_id="msg-123")


class InvalidTokenProvider(PushProvider):
    """Provider that always returns invalid token."""

    @property
    def name(self) -> str:
        return "mock"

    async def send(self, token, notification) -> ProviderResult:
        return ProviderResult(success=False, error="BadDeviceToken", should_invalidate_token=True)


@pytest.mark.asyncio
async def test_succeeds_first_try():
    provider = MockProvider(fail_count=0)
    policy = RetryPolicy(max_attempts=3, base_delay=0.01)
    n = Notification(user_id="u1", title="T", body="B")

    result, attempts = await send_with_retry(provider, "tok1", n, policy)
    assert result.success
    assert attempts == 1


@pytest.mark.asyncio
async def test_retries_on_failure():
    provider = MockProvider(fail_count=2)
    policy = RetryPolicy(max_attempts=3, base_delay=0.01)
    n = Notification(user_id="u1", title="T", body="B")

    result, attempts = await send_with_retry(provider, "tok1", n, policy)
    assert result.success
    assert attempts == 3


@pytest.mark.asyncio
async def test_exhausts_retries():
    provider = MockProvider(fail_count=10)
    policy = RetryPolicy(max_attempts=2, base_delay=0.01)
    n = Notification(user_id="u1", title="T", body="B")

    result, attempts = await send_with_retry(provider, "tok1", n, policy)
    assert not result.success
    assert attempts == 2


@pytest.mark.asyncio
async def test_no_retry_on_invalid_token():
    provider = InvalidTokenProvider()
    policy = RetryPolicy(max_attempts=3, base_delay=0.01)
    n = Notification(user_id="u1", title="T", body="B")

    result, attempts = await send_with_retry(provider, "tok1", n, policy)
    assert not result.success
    assert result.should_invalidate_token
    assert attempts == 1  # No retry


def test_delay_calculation():
    policy = RetryPolicy(base_delay=1.0, max_delay=60.0)
    d1 = policy.delay_for_attempt(1)
    d2 = policy.delay_for_attempt(2)
    d3 = policy.delay_for_attempt(3)
    # Exponential: base delays are 1, 2, 4 (with jitter)
    assert 0.5 <= d1 <= 1.5
    assert 1.0 <= d2 <= 3.0
    assert 2.0 <= d3 <= 6.0


def test_delay_respects_retry_after():
    policy = RetryPolicy(base_delay=1.0)
    delay = policy.delay_for_attempt(1, retry_after=10.0)
    assert delay == 10.0
