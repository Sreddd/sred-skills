"""Token, limite de requisições, filtro de rede local e confirmações pendentes."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass


def new_token() -> str:
    """Token de 256 bits, mostrado uma única vez no pareamento."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_token(presented: str | None, expected_sha256: str | None) -> bool:
    if not presented or not expected_sha256:
        return False
    return hmac.compare_digest(hash_token(presented), expected_sha256)


def is_local_client(host: str | None) -> bool:
    """Aceita só loopback e faixas privadas (rede de casa)."""
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback or ip.is_private or ip.is_link_local


class RateLimiter:
    """Janela deslizante de 60 s por chave (cliente)."""

    def __init__(self, per_minute: int, clock=time.monotonic):
        self.per_minute = per_minute
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= 60:
                hits.popleft()
            if len(hits) >= self.per_minute:
                return False
            hits.append(now)
            return True


@dataclass
class _Pending:
    action: str
    params: dict
    expires_at: float


class ConfirmationStore:
    """Ações sensíveis ficam aqui até o celular confirmar. Uso único, expira em 30 s."""

    def __init__(self, ttl_seconds: float = 30.0, clock=time.monotonic):
        self.ttl = ttl_seconds
        self._clock = clock
        self._items: dict[str, _Pending] = {}
        self._lock = threading.Lock()

    def create(self, action: str, params: dict) -> str:
        confirm_id = secrets.token_urlsafe(16)
        with self._lock:
            self._purge()
            self._items[confirm_id] = _Pending(action, params, self._clock() + self.ttl)
        return confirm_id

    def take(self, confirm_id: str) -> tuple[str, dict] | None:
        with self._lock:
            self._purge()
            item = self._items.pop(confirm_id, None)
        return (item.action, item.params) if item else None

    def _purge(self) -> None:
        now = self._clock()
        for key in [k for k, v in self._items.items() if v.expires_at <= now]:
            del self._items[key]
