from app import config, keys


def test_user_key_only_for_openrouter(monkeypatch):
    monkeypatch.setenv(config.OPENROUTER_API_KEY_ENV, "server-or")
    monkeypatch.setenv("LLM_API_KEY", "own-server")
    token = keys.user_key.set("user-or")
    try:
        assert keys.openrouter(config.OPENROUTER_API_KEY_ENV) == "user-or"
        assert keys.openrouter("LLM_API_KEY") == "own-server"
    finally:
        keys.user_key.reset(token)
    assert keys.openrouter(config.OPENROUTER_API_KEY_ENV) == "server-or"
