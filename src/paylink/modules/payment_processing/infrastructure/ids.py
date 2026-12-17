"""Time-ordered UUIDs (UUIDv7 layout, RFC 9562) for history rows, so ORDER BY occurred_at, id
keeps the order in which changes were made even when two share a timestamp."""
import os
import threading
import time
from uuid import UUID

_lock = threading.Lock()
_last = 0


def uuid7() -> UUID:
    global _last
    with _lock:
        # 48-bit milliseconds + 12-bit sub-counter, strictly increasing within this process
        now = time.time_ns() // 1_000_000 << 12
        _last = max(now, _last + 1)
        stamp = _last
    millis, counter = stamp >> 12, stamp & 0xFFF
    rand = int.from_bytes(os.urandom(8), "big") & ((1 << 62) - 1)
    value = (millis << 80) | (0x7 << 76) | (counter << 64) | (0b10 << 62) | rand
    return UUID(int=value)
