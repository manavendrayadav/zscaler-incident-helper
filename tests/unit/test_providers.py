"""
Unit tests for provider request shapes and model ID round-trips. No network calls.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from llm.base import Message
from llm.factory import all_models

MESSAGES = [Message(role="user", content="hi")]


def _chat_response(content="ok"):
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], model="m", usage=None)


def test_every_listed_model_id_round_trips():
    """IDs from /v1/models must resolve back to the exact provider model name."""
    from api.main import _parse_model_id, list_models

    expected = [(p, m) for p, models in all_models().items() for m in models]
    ids = [card.id for card in list_models().data]
    assert [_parse_model_id(i) for i in ids] == expected


def test_anthropic_omits_temperature_and_skips_thinking_blocks():
    """Claude 5 rejects temperature, and a thinking block can precede the text."""
    from llm.anthropic_provider import AnthropicProvider

    with patch("llm.anthropic_provider.anthropic.Anthropic") as client:
        create = client.return_value.messages.create
        create.return_value = SimpleNamespace(
            content=[
                SimpleNamespace(type="thinking", thinking=""),
                SimpleNamespace(type="text", text="answer"),
            ],
            model="claude-haiku-5-5",
            usage=SimpleNamespace(input_tokens=1, output_tokens=2),
        )
        response = AnthropicProvider().complete(MESSAGES)

    assert response.content == "answer"
    assert "temperature" not in create.call_args.kwargs


def test_openai_sends_parameters_reasoning_models_accept():
    from llm.openai_provider import OpenAIProvider

    with patch("llm.openai_provider.OpenAI") as client:
        create = client.return_value.chat.completions.create
        create.return_value = _chat_response()
        OpenAIProvider().complete(MESSAGES, max_tokens=100)

    kwargs = create.call_args.kwargs
    assert kwargs["max_completion_tokens"] == 100
    assert kwargs["reasoning_effort"] == "none"
    assert "max_tokens" not in kwargs


@pytest.mark.parametrize(
    "module,cls",
    [
        ("openai_provider", "OpenAIProvider"),
        ("openrouter_provider", "OpenRouterProvider"),
        ("ollama_provider", "OllamaProvider"),
    ],
)
def test_empty_reply_becomes_empty_string(module, cls):
    provider_module = __import__(f"llm.{module}", fromlist=[cls])
    client = MagicMock()
    client.chat.completions.create.return_value = _chat_response(content=None)
    with patch.object(provider_module, "OpenAI", return_value=client):
        assert getattr(provider_module, cls)().complete(MESSAGES).content == ""
