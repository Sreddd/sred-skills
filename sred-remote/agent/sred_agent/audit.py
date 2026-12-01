"""Log de auditoria: uma linha JSON por comando. Nunca grava áudio nem o token."""

from __future__ import annotations

import json
import logging
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path


class AuditLog:
    def __init__(self, path: Path | None) -> None:
        self._logger = logging.getLogger(f"sred_agent.audit.{id(self)}")
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        self.records: list[dict] = []
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(message)s"))
            self._logger.addHandler(handler)

    def write(self, *, client: str, action: str | None, outcome: str, detail: str = "", params: dict | None = None) -> None:
        safe_params = dict(params or {})
        if "text" in safe_params:  # não guarda o que foi digitado, só o tamanho
            safe_params["text"] = f"<{len(safe_params['text'])} caracteres>"
        record = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "client": client,
            "action": action,
            "params": safe_params,
            "outcome": outcome,
            "detail": detail[:300],
        }
        self.records.append(record)
        if len(self.records) > 500:
            del self.records[:-500]
        self._logger.info(json.dumps(record, ensure_ascii=False))
