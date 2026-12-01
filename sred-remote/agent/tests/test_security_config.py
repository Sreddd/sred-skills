import pytest

from sred_agent.config import Config, ConfigError
from sred_agent.security import ConfirmationStore, RateLimiter, hash_token, is_local_client, verify_token


def test_token_verification():
    h = hash_token("abc")
    assert verify_token("abc", h)
    assert not verify_token("abd", h)
    assert not verify_token(None, h)
    assert not verify_token("abc", None)


@pytest.mark.parametrize("host, ok", [
    ("127.0.0.1", True), ("192.168.0.10", True), ("10.0.0.5", True), ("::1", True),
    ("8.8.8.8", False), ("testclient", False), (None, False),
])
def test_local_client(host, ok):
    assert is_local_client(host) is ok


def test_rate_limiter_window():
    now = [0.0]
    rl = RateLimiter(2, clock=lambda: now[0])
    assert rl.allow("a") and rl.allow("a") and not rl.allow("a")
    now[0] = 61
    assert rl.allow("a")


def test_confirmation_expires():
    now = [0.0]
    store = ConfirmationStore(ttl_seconds=30, clock=lambda: now[0])
    cid = store.create("system.shutdown", {})
    now[0] = 31
    assert store.take(cid) is None


@pytest.mark.parametrize("apps", [
    {"x": "C:/Windows/System32/cmd"},     # sem .exe/.lnk
    {"x": "cmd.exe"},                     # caminho relativo
    {"x": "steam://run/730"},             # não é rungameid
    {"Bad Name!": "steam://rungameid/1"}, # nome inválido
])
def test_rejects_bad_app_targets(apps):
    with pytest.raises(ConfigError):
        Config(apps=apps).validate()


def test_rejects_non_https_site():
    with pytest.raises(ConfigError):
        Config(sites={"x": "http://exemplo.com"}).validate()
