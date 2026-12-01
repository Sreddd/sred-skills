"""Configuração do agente: token (só o hash), porta, apps e sites permitidos.

O arquivo fica em %APPDATA%/SredRemote/config.json no Windows e em
~/.config/sred-remote/config.json nos outros sistemas.
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_PORT = 8765

# Alvos aceitos para "abrir app": URL de jogo da Steam ou executável/atalho local.
_STEAM_GAME = re.compile(r"^steam://rungameid/\d{1,10}$")
_EXEC_SUFFIXES = (".exe", ".lnk")
_NAME = re.compile(r"^[a-z0-9 ]{1,40}$")


class ConfigError(ValueError):
    """Configuração inválida. O agente se recusa a subir com ela."""


def config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "SredRemote"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "sred-remote"


def validate_app_target(target: str) -> str:
    if _STEAM_GAME.match(target):
        return target
    path = Path(target)
    if path.is_absolute() and path.suffix.lower() in _EXEC_SUFFIXES:
        return target
    raise ConfigError(f"alvo de app não permitido: {target!r} (use steam://rungameid/<id> ou caminho absoluto .exe/.lnk)")


def validate_site_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ConfigError(f"site não permitido: {url!r} (só https)")
    return url


def validate_name(name: str) -> str:
    if not _NAME.match(name):
        raise ConfigError(f"nome inválido: {name!r} (minúsculas, números e espaço, até 40)")
    return name


@dataclass
class Config:
    token_sha256: str | None = None
    port: int = DEFAULT_PORT
    apps: dict[str, str] = field(default_factory=dict)
    sites: dict[str, str] = field(default_factory=dict)
    rate_limit_per_minute: int = 30

    def validate(self) -> "Config":
        if not (1024 <= self.port <= 65535):
            raise ConfigError("porta deve estar entre 1024 e 65535")
        if self.token_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", self.token_sha256):
            raise ConfigError("token_sha256 inválido")
        self.apps = {validate_name(k): validate_app_target(v) for k, v in self.apps.items()}
        self.sites = {validate_name(k): validate_site_url(v) for k, v in self.sites.items()}
        if not (1 <= self.rate_limit_per_minute <= 600):
            raise ConfigError("rate_limit_per_minute fora do intervalo 1..600")
        return self

    @classmethod
    def load(cls, path: Path | None = None) -> "Config":
        path = path or config_dir() / "config.json"
        if not path.exists():
            return cls().validate()
        data = json.loads(path.read_text(encoding="utf-8"))
        allowed = {"token_sha256", "port", "apps", "sites", "rate_limit_per_minute"}
        unknown = set(data) - allowed
        if unknown:
            raise ConfigError(f"chaves desconhecidas na config: {sorted(unknown)}")
        return cls(**data).validate()

    def save(self, path: Path | None = None) -> Path:
        path = path or config_dir() / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "token_sha256": self.token_sha256,
            "port": self.port,
            "apps": self.apps,
            "sites": self.sites,
            "rate_limit_per_minute": self.rate_limit_per_minute,
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        return path
