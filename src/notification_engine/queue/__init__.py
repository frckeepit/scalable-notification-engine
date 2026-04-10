"""Event queue abstraction with Redis Streams and in-memory backends."""

from notification_engine.queue.memory_queue import MemoryQueue

__all__ = ["MemoryQueue"]
