"""Tests for token bucket rate limiter."""

import time

from notification_engine.reliability.rate_limiter import TokenBucketRateLimiter


def test_allows_within_burst():
    rl = TokenBucketRateLimiter(tokens_per_second=10, burst_size=5)
    for _ in range(5):
        assert rl.allow()


def test_rejects_over_burst():
    rl = TokenBucketRateLimiter(tokens_per_second=10, burst_size=3)
    for _ in range(3):
        rl.allow()
    assert not rl.allow()


def test_refills_over_time():
    rl = TokenBucketRateLimiter(tokens_per_second=100, burst_size=1)
    rl.allow()  # Use the one token
    assert not rl.allow()  # Empty
    time.sleep(0.02)  # Should get ~2 tokens back at 100/sec
    assert rl.allow()


def test_wait_time():
    rl = TokenBucketRateLimiter(tokens_per_second=10, burst_size=1)
    rl.allow()  # Drain
    wait = rl.wait_time()
    assert wait > 0
    assert wait <= 0.2  # Should be ~0.1s


def test_available_tokens():
    rl = TokenBucketRateLimiter(tokens_per_second=10, burst_size=5)
    assert rl.available_tokens == 5.0
    rl.allow()
    assert rl.available_tokens < 5.0


def test_to_dict():
    rl = TokenBucketRateLimiter(tokens_per_second=100, burst_size=50)
    d = rl.to_dict()
    assert d["tokens_per_second"] == 100
    assert d["burst_size"] == 50
