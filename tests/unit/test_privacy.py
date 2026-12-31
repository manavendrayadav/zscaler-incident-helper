"""Attached images must only ever reach the local (Ollama) provider."""

from unittest.mock import MagicMock, patch

import pytest

AUTH = {"Authorization": "Bearer zih-api"}
IMAGE_MESSAGE = {
    "role": "user",
    "content": [
        {"type": "text", "text": "What error is this?"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,aGk="}},
    ],
}


@pytest.fixture
def api():
    """TestClient plus mocks for retrieval and generation (no models, no Qdrant)."""
    from fastapi.testclient import TestClient

    from api.main import app

    llm = MagicMock(content="ok", prompt_tokens=1, completion_tokens=1)
    with (
        patch("api.main.retrieve", return_value=[]) as retrieve,
        patch("api.main.generate", return_value=llm) as generate,
    ):
        yield TestClient(app), retrieve, generate


def _post(client, model):
    return client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={"model": model, "messages": [IMAGE_MESSAGE]},
    )


@pytest.mark.parametrize(
    "model",
    [
        "zih/groq-llama-3-3-70b-versatile",
        "zih/openai-gpt-4o",
        "zih/anthropic-claude-haiku-5-5",
        "zih/openrouter-openai-gpt-4o-mini",
        "not-a-real-model",
    ],
)
def test_image_to_hosted_provider_is_refused(api, model):
    client, retrieve, generate = api

    resp = _post(client, model)

    assert resp.status_code == 400
    assert "ollama" in resp.json()["detail"].lower()
    retrieve.assert_not_called()
    generate.assert_not_called()


def test_image_to_ollama_is_allowed(api):
    client, _, generate = api

    resp = _post(client, "zih/ollama-llava")

    assert resp.status_code == 200
    assert generate.call_args.kwargs["original_images"]
