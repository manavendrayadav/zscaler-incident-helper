from groq import Groq

from config import cfg
from llm.base import BaseLLMProvider, LLMResponse, Message

MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
]


class GroqProvider(BaseLLMProvider):
    name = "groq"

    def __init__(self):
        self._client = Groq(api_key=cfg.GROQ_API_KEY)

    def complete(
        self,
        messages: list[Message],
        model: str = "openai/gpt-oss-120b",
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        # gpt-oss reasons before answering; keep that short so it leaves room for the reply.
        extra = {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else None
        resp = self._client.chat.completions.create(
            model=model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            temperature=temperature,
            max_tokens=max_tokens,
            extra_body=extra,
        )
        return LLMResponse(
            content=resp.choices[0].message.content,
            model=resp.model,
            provider=self.name,
            prompt_tokens=resp.usage.prompt_tokens,
            completion_tokens=resp.usage.completion_tokens,
        )

    @classmethod
    def available_models(cls) -> list[str]:
        return MODELS
