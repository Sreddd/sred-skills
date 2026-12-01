import pytest
from fastapi.testclient import TestClient

from sred_agent.config import Config
from sred_agent.executor import DryRunBackend
from sred_agent.security import hash_token
from sred_agent.server import create_app

TOKEN = "token-de-teste-com-tamanho-suficiente"


def make(client_ip="127.0.0.1", rate=30):
    cfg = Config(token_sha256=hash_token(TOKEN), apps={"cs": "steam://rungameid/730"},
                 sites={"netflix": "https://www.netflix.com"}, rate_limit_per_minute=rate).validate()
    backend = DryRunBackend()
    client = TestClient(create_app(cfg, backend), client=(client_ip, 50000))
    return client, backend


AUTH = {"Authorization": f"Bearer {TOKEN}"}


def test_health_is_open_but_actions_need_token():
    c, backend = make()
    assert c.get("/v1/health").json()["paired"] is True
    assert c.post("/v1/actions", json={"action": "media.next"}).status_code == 401
    assert c.post("/v1/actions", json={"action": "media.next"}, headers={"Authorization": "Bearer errado"}).status_code == 401
    assert backend.calls == []


def test_runs_allowed_action():
    c, backend = make()
    r = c.post("/v1/actions", json={"action": "volume.up", "params": {"steps": 3}}, headers=AUTH)
    assert r.status_code == 200
    assert backend.calls == [("volume.up", {"steps": 3})]


@pytest.mark.parametrize("body", [
    {"action": "shell.exec", "params": {"cmd": "calc"}},
    {"action": "volume.up", "params": {"steps": 999}},
    {"action": "media.next", "params": {"extra": 1}},
    {"action": "keys.press", "params": {"key": "win"}},
])
def test_rejects_unknown_or_invalid(body):
    c, backend = make()
    assert c.post("/v1/actions", json=body, headers=AUTH).status_code == 422
    assert backend.calls == []


def test_app_outside_allowlist_is_refused():
    c, backend = make()
    r = c.post("/v1/actions", json={"action": "app.open", "params": {"name": "cmd"}}, headers=AUTH)
    assert r.status_code == 404
    assert backend.calls == []


def test_sensitive_action_requires_single_use_confirmation():
    c, backend = make()
    r = c.post("/v1/say", json={"text": "desliga o computador"}, headers=AUTH)
    assert r.status_code == 202
    confirm_id = r.json()["confirm_id"]
    assert backend.calls == []

    assert c.post("/v1/confirm", json={"confirm_id": confirm_id}, headers=AUTH).status_code == 200
    assert backend.calls == [("system.shutdown", {})]
    # Reusar a confirmação falha.
    assert c.post("/v1/confirm", json={"confirm_id": confirm_id}, headers=AUTH).status_code == 410


def test_say_understands_and_rejects():
    c, backend = make()
    assert c.post("/v1/say", json={"text": "próximo episódio"}, headers=AUTH).status_code == 200
    assert c.post("/v1/say", json={"text": "apaga meus arquivos"}, headers=AUTH).status_code == 422
    assert backend.calls == [("media.next_episode", {})]


def test_blocks_non_local_clients():
    c, backend = make(client_ip="8.8.8.8")
    assert c.post("/v1/actions", json={"action": "media.next"}, headers=AUTH).status_code == 403
    assert backend.calls == []


def test_rate_limit():
    c, _ = make(rate=3)
    codes = [c.post("/v1/actions", json={"action": "media.next"}, headers=AUTH).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
