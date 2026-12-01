"""Lista fechada de ações. Nada fora daqui é executado.

Cada ação tem um schema de parâmetros (pydantic, sem campos extras) e uma flag
`sensitive`: ações sensíveis só rodam depois de confirmação no celular.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class _NoParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Steps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: int = Field(default=2, ge=1, le=20)


class _Named(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=40)


Key = Literal["up", "down", "left", "right", "enter", "esc", "space", "tab", "f"]


class _KeyParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Key


class _TypeParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=200)


@dataclass(frozen=True)
class ActionSpec:
    name: str
    description: str
    params: type[BaseModel]
    sensitive: bool = False


ACTIONS: dict[str, ActionSpec] = {
    spec.name: spec
    for spec in [
        ActionSpec("media.play_pause", "Play/pausa", _NoParams),
        ActionSpec("media.next", "Próxima faixa/vídeo", _NoParams),
        ActionSpec("media.previous", "Faixa/vídeo anterior", _NoParams),
        ActionSpec("media.next_episode", "Próximo episódio (Shift+N)", _NoParams),
        ActionSpec("media.fullscreen", "Alterna tela cheia (tecla F)", _NoParams),
        ActionSpec("volume.up", "Aumenta o volume", _Steps),
        ActionSpec("volume.down", "Diminui o volume", _Steps),
        ActionSpec("volume.mute", "Liga/desliga o mudo", _NoParams),
        ActionSpec("app.open", "Abre um app ou jogo da lista do usuário", _Named),
        ActionSpec("site.open", "Abre um site da lista do usuário", _Named),
        ActionSpec("keys.press", "Pressiona uma tecla de navegação", _KeyParams),
        ActionSpec("keys.type", "Digita um texto", _TypeParams, sensitive=True),
        ActionSpec("window.close", "Fecha a janela ativa (Alt+F4)", _NoParams, sensitive=True),
        ActionSpec("system.lock", "Bloqueia a tela", _NoParams),
        ActionSpec("system.sleep", "Suspende o PC", _NoParams, sensitive=True),
        ActionSpec("system.shutdown", "Desliga o PC", _NoParams, sensitive=True),
    ]
}


class ActionError(ValueError):
    """Ação desconhecida ou parâmetros inválidos."""


def validate_action(action: str, params: dict | None) -> tuple[ActionSpec, dict]:
    spec = ACTIONS.get(action)
    if spec is None:
        raise ActionError(f"ação desconhecida: {action!r}")
    try:
        model = spec.params.model_validate(params or {})
    except ValidationError as exc:
        raise ActionError(f"parâmetros inválidos para {action}: {exc.errors(include_url=False)}") from exc
    return spec, model.model_dump()
