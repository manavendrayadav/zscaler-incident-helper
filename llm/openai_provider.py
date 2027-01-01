from typing import Any

from openai import OpenAI

from config import cfg
from llm.base import BaseLLMProvider, LLMResponse, Message

MODELS = [
    "gpt-6-luna",
    "gpt-5.6-terra",
    "gpt-5.6-sol",
]


class OpenAIProvider(BaseLLMProvider):
    name = "openai"

    def __init__(self):
        self._client = OpenAI(api_key=cfg.OPENAI_API_KEY)

    def complete(
        self,
        messages: list[Message],
        model: str = "gpt-6-luna",
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        payload: Any = [{"role": m.role, "content": m.content} for m in messages]
        # Reasoning models accept temperature only with effort "none", and take
        # max_completion_tokens rather than max_tokens.
        resp = self._client.chat.completions.create(
            model=model,
            messages=payload,
            temperature=temperature,
            max_completion_tokens=max_tokens,
            reasoning_effort="none",
        )
        return LLMResponse(
            content=resp.choices[0].message.content or "",
            model=resp.model,
            provider=self.name,
            prompt_tokens=resp.usage.prompt_tokens if resp.usage else 0,
            completion_tokens=resp.usage.completion_tokens if resp.usage else 0,
        )

    @classmethod
    def available_models(cls) -> list[str]:
        return MODELS
