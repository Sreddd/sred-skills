"""Retry policy for forwarding batches to the downstream sink."""

import random

_BASE_DELAY = 0.5
_MAX_DELAY = 8.0

MAX_ATTEMPTS = 5

_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


def should_retry(status: int, attempt: int) -> bool:
    """Whether a forward that returned ``status`` may be sent again."""
    return attempt < MAX_ATTEMPTS and status in _RETRYABLE_STATUS


def backoff_seconds(attempt: int) -> float:
    """Delay before retry number ``attempt``, counting from zero.

    Documented contract: the returned delay never exceeds ``_MAX_DELAY``.
    """
    delay = _BASE_DELAY * (2**attempt)

    if delay > _MAX_DELAY:
        delay = _MAX_DELAY

    return delay + random.random() * delay
