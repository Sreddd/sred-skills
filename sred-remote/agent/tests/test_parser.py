import pytest

from sred_agent.config import Config
from sred_agent.parser import parse

CFG = Config(apps={"steam": "steam://rungameid/0", "cs": "steam://rungameid/730"},
             sites={"netflix": "https://www.netflix.com"})


@pytest.mark.parametrize("phrase, expected", [
    ("Próximo episódio", ("media.next_episode", {})),
    ("pausa", ("media.play_pause", {})),
    ("continua o vídeo", ("media.play_pause", {})),
    ("próximo", ("media.next", {})),
    ("volta", ("media.previous", {})),
    ("tela cheia", ("media.fullscreen", {})),
    ("aumenta o volume", ("volume.up", {"steps": 2})),
    ("aumenta o volume em 5", ("volume.up", {"steps": 5})),
    ("abaixa o som três vezes", ("volume.down", {"steps": 3})),
    ("muta", ("volume.mute", {})),
    ("abre o cs", ("app.open", {"name": "cs"})),
    ("abre a netflix", ("site.open", {"name": "netflix"})),
    ("desliga o PC", ("system.shutdown", {})),
    ("bloqueia a tela", ("system.lock", {})),
    ("fecha a janela", ("window.close", {})),
    ("Digita Olá Mundo", ("keys.type", {"text": "Olá Mundo"})),
    ("enter", ("keys.press", {"key": "enter"})),
    ("seta pra direita", ("keys.press", {"key": "right"})),
])
def test_known_phrases(phrase, expected):
    assert parse(phrase, CFG) == expected


@pytest.mark.parametrize("phrase", ["abre o bloco de notas", "faz um café", "", "rm -rf /"])
def test_unknown_phrases_return_none(phrase):
    assert parse(phrase, CFG) is None
