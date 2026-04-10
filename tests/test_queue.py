"""Tests for in-memory queue."""

import pytest

from notification_engine.queue.memory_queue import MemoryQueue


@pytest.mark.asyncio
async def test_publish_and_consume():
    q = MemoryQueue()
    msg_id = await q.publish({"user": "u1", "title": "hi"}, priority=3)
    assert msg_id

    data = await q.consume(timeout=1.0)
    assert data is not None
    assert data["user"] == "u1"


@pytest.mark.asyncio
async def test_priority_ordering():
    q = MemoryQueue()
    await q.publish({"msg": "low"}, priority=5)
    await q.publish({"msg": "critical"}, priority=1)
    await q.publish({"msg": "normal"}, priority=3)

    first = await q.consume(timeout=1.0)
    assert first["msg"] == "critical"

    second = await q.consume(timeout=1.0)
    assert second["msg"] == "normal"

    third = await q.consume(timeout=1.0)
    assert third["msg"] == "low"


@pytest.mark.asyncio
async def test_consume_empty_returns_none():
    q = MemoryQueue()
    data = await q.consume(timeout=0.1)
    assert data is None


@pytest.mark.asyncio
async def test_acknowledge():
    q = MemoryQueue()
    await q.publish({"msg": "test"}, priority=3)
    data = await q.consume(timeout=1.0)
    assert q.pending_count == 1
    await q.acknowledge(data["_message_id"])
    assert q.pending_count == 0
