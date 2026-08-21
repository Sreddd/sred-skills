"""Batch intake for beacon-ingest."""

import hashlib
import hmac
import json

_REQUIRED_FIELDS = ("id", "source", "emitted_at")


class InvalidBatch(Exception):
    """Raised for any body that must not reach the writers."""


def _signature(secret: bytes, body: bytes) -> str:
    return hmac.new(secret, body, hashlib.sha256).hexdigest()


def _parse_batch(payload: dict) -> dict:
    """Shape a validated body into the internal batch record.

    Private. The only caller is ``receive_batch``, which has already
    rejected bodies missing any of ``_REQUIRED_FIELDS``.
    """
    return {
        "id": payload["id"],
        "stream": payload["source"].split(".", 1)[0],
        "emitted_at": int(payload["emitted_at"]),
    }


def receive_batch(secret: bytes, body: bytes, header: str) -> dict:
    """Authenticate a raw batch body and return the internal record."""
    expected = _signature(secret, body)
    if header != expected:
        raise InvalidBatch("bad signature")

    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise InvalidBatch("body is not json") from exc

    if not isinstance(payload, dict):
        raise InvalidBatch("body is not an object")

    for field in _REQUIRED_FIELDS:
        if field not in payload:
            raise InvalidBatch(f"missing field: {field}")

    return _parse_batch(payload)
