"""Executa ações já validadas.

`WindowsBackend` usa a API do Windows via ctypes, sem dependências extras.
`DryRunBackend` só registra o que faria; é usado nos testes e fora do Windows.
Nenhum backend chama shell nem monta comando a partir de texto do usuário.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import webbrowser
from typing import Protocol

from .config import Config, validate_app_target, validate_site_url

log = logging.getLogger("sred_agent.executor")


class Backend(Protocol):
    calls: list

    def run(self, action: str, params: dict, config: Config) -> str: ...


class NotInListError(ValueError):
    pass


def _resolve_app(name: str, config: Config) -> str:
    target = config.apps.get(name)
    if target is None:
        raise NotInListError(f"app {name!r} não está na sua lista")
    return validate_app_target(target)


def _resolve_site(name: str, config: Config) -> str:
    url = config.sites.get(name)
    if url is None:
        raise NotInListError(f"site {name!r} não está na sua lista")
    return validate_site_url(url)


class DryRunBackend:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def run(self, action: str, params: dict, config: Config) -> str:
        if action == "app.open":
            _resolve_app(params["name"], config)
        elif action == "site.open":
            _resolve_site(params["name"], config)
        self.calls.append((action, params))
        log.info("dry-run: %s %s", action, params)
        return "simulado"


# Códigos de tecla virtual do Windows.
VK = {
    "media_next": 0xB0, "media_prev": 0xB1, "media_play_pause": 0xB3,
    "vol_mute": 0xAD, "vol_down": 0xAE, "vol_up": 0xAF,
    "shift": 0x10, "alt": 0x12, "f4": 0x73, "n": 0x4E, "f": 0x46,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "enter": 0x0D, "esc": 0x1B, "space": 0x20, "tab": 0x09,
}


class WindowsBackend:
    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.calls: list[tuple[str, dict]] = []
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._ctypes = ctypes
        self._wintypes = wintypes

    # --- teclado ---------------------------------------------------------
    def _key(self, vk: int, up: bool = False) -> None:
        KEYEVENTF_KEYUP = 0x0002
        self._user32.keybd_event(vk, 0, KEYEVENTF_KEYUP if up else 0, 0)

    def _tap(self, *vks: int) -> None:
        for vk in vks:
            self._key(vk)
        for vk in reversed(vks):
            self._key(vk, up=True)

    def _type_unicode(self, text: str) -> None:
        ctypes, wintypes = self._ctypes, self._wintypes
        INPUT_KEYBOARD, KEYEVENTF_UNICODE, KEYEVENTF_KEYUP = 1, 0x0004, 0x0002

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        class _U(ctypes.Union):
            # MOUSEINPUT é o maior membro; o padding garante o tamanho correto de INPUT.
            _fields_ = [("ki", KEYBDINPUT), ("_pad", ctypes.c_byte * 32)]

        class INPUT(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("u", _U)]

        events = []
        data = text.encode("utf-16-le")
        for i in range(0, len(data), 2):
            code = int.from_bytes(data[i:i + 2], "little")
            for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
                events.append(INPUT(type=INPUT_KEYBOARD, u=_U(ki=KEYBDINPUT(0, code, flags, 0, 0))))
        arr = (INPUT * len(events))(*events)
        self._user32.SendInput(len(events), arr, ctypes.sizeof(INPUT))

    # --- ações -----------------------------------------------------------
    def run(self, action: str, params: dict, config: Config) -> str:
        import os

        self.calls.append((action, params))
        match action:
            case "media.play_pause":
                self._tap(VK["media_play_pause"])
            case "media.next":
                self._tap(VK["media_next"])
            case "media.previous":
                self._tap(VK["media_prev"])
            case "media.next_episode":
                self._tap(VK["shift"], VK["n"])
            case "media.fullscreen":
                self._tap(VK["f"])
            case "volume.up" | "volume.down":
                vk = VK["vol_up"] if action == "volume.up" else VK["vol_down"]
                for _ in range(params["steps"]):
                    self._tap(vk)
            case "volume.mute":
                self._tap(VK["vol_mute"])
            case "app.open":
                os.startfile(_resolve_app(params["name"], config))  # type: ignore[attr-defined]
            case "site.open":
                webbrowser.open(_resolve_site(params["name"], config))
            case "keys.press":
                self._tap(VK[params["key"]])
            case "keys.type":
                self._type_unicode(params["text"])
            case "window.close":
                self._tap(VK["alt"], VK["f4"])
            case "system.lock":
                self._user32.LockWorkStation()
            case "system.sleep":
                ctypes = self._ctypes
                ctypes.WinDLL("powrprof").SetSuspendState(False, False, False)
            case "system.shutdown":
                # Argumentos fixos, sem shell.
                subprocess.run(["shutdown", "/s", "/t", "5"], check=True, shell=False)
            case _:
                raise ValueError(f"sem implementação para {action}")
        return "ok"


def default_backend() -> Backend:
    if sys.platform == "win32":
        return WindowsBackend()
    log.warning("Fora do Windows: usando DryRunBackend (nada é executado de verdade).")
    return DryRunBackend()
