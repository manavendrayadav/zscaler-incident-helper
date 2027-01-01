import anthropic

from config import cfg
from llm.base import BaseLLMProvider, LLMResponse, Message

MODELS = [
    "claude-fable-5-2",
    "claude-opus-5-6",
    "claude-sonnet-5-6",
    "claude-haiku-5-5",
]


class AnthropicProvider(BaseLLMProvider):
    name = "anthropic"

    def __init__(self):
        self._client = anthropic.Anthropic(api_key=cfg.ANTHROPIC_API_KEY)

    def complete(
        self,
        messages: list[Message],
        model: str = "claude-haiku-5-5",
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        # Anthropic API requires the system prompt as a separate kwarg,
        # not as a message with role="system".
        system_content = " ".join(
            m.content for m in messages if m.role == "system" and isinstance(m.content, str)
        )
        user_messages = [
            {"role": m.role, "content": m.content} for m in messages if m.role != "system"
        ]

        kwargs: dict = {
            "model": model,
            # No temperature: Claude 5 models reject sampling parameters.
            "max_tokens": max_tokens,
            "messages": user_messages,
        }
        if system_content:
            kwargs["system"] = system_content

        resp = self._client.messages.create(**kwargs)

        return LLMResponse(
            # A thinking block can come before the text, so select by type.
            content="".join(block.text for block in resp.content if block.type == "text"),
            model=resp.model,
            provider=self.name,
            prompt_tokens=resp.usage.input_tokens,
            completion_tokens=resp.usage.output_tokens,
        )

    @classmethod
    def available_models(cls) -> list[str]:
        return MODELS
