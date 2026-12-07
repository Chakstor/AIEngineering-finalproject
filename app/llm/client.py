import time

import litellm
from pydantic import BaseModel

from app.config import get_settings


class LLMResult(BaseModel):
    """What every LLM call returns: the answer plus what it cost us."""

    text: str
    model: str
    cost_usd: float
    latency_ms: int


class LLMClient:
    """Thin wrapper around LiteLLM. The rest of the app only talks to this class."""

    def __init__(self, model: str | None = None) -> None:
        settings = get_settings()
        self.model = model or settings.llm_primary_model
        self._api_key = (
            settings.openai_api_key.get_secret_value()
            if settings.openai_api_key
            else None
        )

    def complete(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.3,
    ) -> LLMResult:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        start = time.perf_counter()
        response = litellm.completion(
            model=self.model,
            messages=messages,
            temperature=temperature,
            api_key=self._api_key
        )

        latency_ms = int((time.perf_counter() - start) * 1000)

        return LLMResult(
            text=response.choices[0].message.content or "",
            model=response.model,
            cost_usd=litellm.completion_cost(completion_response=response),
            latency_ms=latency_ms
        )