"""Transforma frases fixas em português em ações, sem IA.

Frases que não casam com nenhuma regra retornam None; no plano Pro elas vão
para o backend (LLM), que devolve uma ação da mesma lista fechada.
"""

from __future__ import annotations

import re
import unicodedata

from .config import Config

_NUMBERS = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
    "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10,
}

_KEYS = {
    "cima": "up", "pra cima": "up", "baixo": "down", "pra baixo": "down",
    "esquerda": "left", "direita": "right", "enter": "enter", "confirma": "enter",
    "esc": "esc", "escape": "esc", "espaco": "space", "tab": "tab",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _steps(text: str, default: int = 2) -> int:
    m = re.search(r"\b(\d{1,2})\b", text)
    if m:
        return max(1, min(20, int(m.group(1))))
    for word, value in _NUMBERS.items():
        if re.search(rf"\b{word}\b", text):
            return value
    return default


def _strip_articles(name: str) -> str:
    return re.sub(r"^(o|a|os|as|um|uma|no|na)\s+", "", name).strip()


def parse(phrase: str, config: Config) -> tuple[str, dict] | None:
    raw = phrase.strip()
    t = normalize(raw)
    if not t:
        return None

    # "digita ..." preserva o texto original (com acentos e maiúsculas).
    m = re.match(r"^\s*(?:digita|digite|escreve|escreva)\s+(.+)$", raw, re.IGNORECASE)
    if m:
        return "keys.type", {"text": m.group(1).strip()[:200]}

    if re.search(r"\bproximo episodio\b", t):
        return "media.next_episode", {}
    if re.search(r"\btela cheia\b", t):
        return "media.fullscreen", {}
    if re.search(r"\b(pausa|pausar|pause|play|despausa|continua|continuar|toca|tocar)\b", t):
        return "media.play_pause", {}
    if re.search(r"\b(proxim[oa]|avanca|pula)\b", t):
        return "media.next", {}
    if re.search(r"\b(anterior|volta|voltar)\b", t) and "volume" not in t:
        return "media.previous", {}

    if re.search(r"\b(muta|mudo|silencio|desmuta)\b", t):
        return "volume.mute", {}
    if re.search(r"\b(aumenta|aumentar|sobe|subir|mais alto)\b", t) and ("volume" in t or "som" in t or "alto" in t):
        return "volume.up", {"steps": _steps(t)}
    if re.search(r"\b(abaixa|abaixar|diminui|diminuir|desce|mais baixo)\b", t) and ("volume" in t or "som" in t or "baixo" in t):
        return "volume.down", {"steps": _steps(t)}

    if re.search(r"\bfecha(r)? (a )?janela\b", t):
        return "window.close", {}
    if re.search(r"\b(bloqueia|bloquear|trava|travar)\b", t):
        return "system.lock", {}
    if re.search(r"\b(suspende|suspender|dorme|hiberna)\b", t):
        return "system.sleep", {}
    if re.search(r"\b(desliga|desligar)\b", t) and re.search(r"\b(pc|computador|maquina)\b", t):
        return "system.shutdown", {}

    m = re.match(r"^(?:abre|abrir|abra|inicia|iniciar|joga|jogar|bota|coloca)\s+(.+)$", t)
    if m:
        name = _strip_articles(m.group(1))
        if name in config.apps:
            return "app.open", {"name": name}
        if name in config.sites:
            return "site.open", {"name": name}
        return None

    for word, key in _KEYS.items():
        if t == word or t == f"aperta {word}" or t == f"seta {word}" or t == f"seta pra {word}":
            return "keys.press", {"key": key}

    return None
