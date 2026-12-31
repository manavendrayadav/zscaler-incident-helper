"""LOGS_LOCAL_ONLY keeps pasted logs away from hosted providers."""

from unittest.mock import MagicMock, patch

import pytest

from config import cfg

AUTH = {"Authorization": "Bearer zih-api"}
LOG = "\n".join(f"2026-05-28T10:15:0{i} ERROR zpa connector enrollment FAILED" for i in range(4))
HOSTED = "zih/groq-llama-3-3-70b-versatile"


@pytest.fixture
def api():
    from fastapi.testclient import TestClient

    from api.main import app

    llm = MagicMock(content="ok", prompt_tokens=1, completion_tokens=1)
    with (
        patch("api.main.retrieve", return_value=[]),
        patch("api.main.generate", return_value=llm) as generate,
    ):
        yield TestClient(app), generate


def _post(client, model, text):
    return client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={"model": model, "messages": [{"role": "user", "content": text}]},
    )


def test_log_to_hosted_model_is_refused_when_enabled(api, monkeypatch):
    monkeypatch.setattr(cfg, "LOGS_LOCAL_ONLY", True)
    client, generate = api

    resp = _post(client, HOSTED, LOG)

    assert resp.status_code == 400
    assert "ollama" in resp.json()["detail"].lower()
    generate.assert_not_called()


@pytest.mark.parametrize(
    ("enabled", "model", "text"),
    [
        (True, "zih/ollama-llama3", LOG),
        (True, HOSTED, "How do I configure a PAC file?"),
        (False, HOSTED, LOG),
    ],
)
def test_other_requests_are_unaffected(api, monkeypatch, enabled, model, text):
    monkeypatch.setattr(cfg, "LOGS_LOCAL_ONLY", enabled)
    client, _ = api

    assert _post(client, model, text).status_code == 200
