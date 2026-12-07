import time
from functools import lru_cache
from typing import TypeVar

import instructor
import litellm
from pydantic import BaseModel

from app.config import get_settings

T = TypeVar("T", bound=BaseModel)


class LLMCallInfo(BaseModel):
    """Metadata of one LLM call: which model answered, cost and latency"""

    model: str
    cost_usd: float
    latency_ms: int


class LLMResult(LLMCallInfo):
    """Free-text answer plus metadata"""

    text: str


class LLMClient:
    """Thin wrapper around LiteLLM. The rest of the app only talks to this class."""

    def __init__(self, model: str | None = None) -> None:
        settings = get_settings()
        self.model = model or settings.llm_primary_model
        self._api_key = (
            settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
        )
        self._instructor = instructor.from_litellm(litellm.completion)

    def _build_messages(self, prompt: str, system: str | None) -> list[dict[str, str]]:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return messages

    def complete(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.3,
    ) -> LLMResult:
        start = time.perf_counter()
        response = litellm.completion(
            model=self.model,
            messages=self._build_messages(prompt, system),
            temperature=temperature,
            api_key=self._api_key,
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        return LLMResult(
            text=response.choices[0].message.content or "",
            model=response.model,
            cost_usd=litellm.completion_cost(completion_response=response),
            latency_ms=latency_ms,
        )

    def complete_structured(
        self,
        prompt: str,
        response_model: type[T],
        system: str | None = None,
        temperature: float = 0.3,
        max_retries: int = 2,
    ) -> tuple[T, LLMCallInfo]:
        """Ask the LLM for an answer that matches `response_model`, validated by Pydantic."""
        start = time.perf_counter()
        data, raw = self._instructor.chat.completions.create_with_completion(
            model=self.model,
            messages=self._build_messages(prompt, system),
            response_model=response_model,
            temperature=temperature,
            max_retries=max_retries,
            api_key=self._api_key,
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        info = LLMCallInfo(
            model=raw.model,
            cost_usd=litellm.completion_cost(completion_response=raw),
            latency_ms=latency_ms,
        )
        return data, info


@lru_cache
def get_llm_client() -> LLMClient:
    """Single shared LLMClient for the whole app."""
    return LLMClient()
