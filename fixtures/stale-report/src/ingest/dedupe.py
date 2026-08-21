"""Duplicate suppression for incoming batches."""

import time

_TTL_SECONDS = 24 * 60 * 60


class DedupeIndex:
    """In-process record of batch keys already admitted, bounded by a TTL."""

    def __init__(self, ttl_seconds: float = _TTL_SECONDS) -> None:
        self._ttl = ttl_seconds
        self._seen: dict[str, float] = {}

    def _prune(self, now: float) -> None:
        expired = [key for key, at in self._seen.items() if now - at > self._ttl]
        for key in expired:
            del self._seen[key]

    def admit(self, key: str) -> bool:
        """True the first time ``key`` is seen, False on a redelivery."""
        now = time.monotonic()
        self._prune(now)

        if key in self._seen:
            return False

        self._seen[key] = now
        return True

    def size(self) -> int:
        return len(self._seen)
