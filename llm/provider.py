"""Port + Adapter.

`LLMProvider` is the port the rest of the app depends on.
`LiteLLMProvider` is the adapter: the only file that imports litellm.
Swap it for a fake in tests, or for a different SDK later, with zero changes elsewhere.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, Sequence

from .config import LLMSettings
from .errors import LLMConfigError, LLMProviderError


@dataclass(frozen=True)
class Message:
    role: str      # "system" | "user" | "assistant"
    content: str


class LLMProvider(Protocol):
    async def complete(self, messages: Sequence[Message], model: str | None = None) -> str: ...


class LiteLLMProvider:
    def __init__(self, settings: LLMSettings):
        self._s = settings

    async def complete(self, messages: Sequence[Message], model: str | None = None) -> str:
        import litellm  # lazy: keeps app import fast, isolates the dependency

        kwargs = dict(
            model=model or self._s.model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            temperature=self._s.temperature,
            max_tokens=self._s.max_tokens,
            timeout=self._s.timeout_s,
            num_retries=self._s.num_retries,
        )
        if self._s.api_base:
            kwargs["api_base"] = self._s.api_base
        if self._s.api_key:
            kwargs["api_key"] = self._s.api_key
        if self._s.fallback_models:
            kwargs["fallbacks"] = self._s.fallback_models

        try:
            resp = await litellm.acompletion(**kwargs)
            return (resp.choices[0].message.content or "").strip()
        except (litellm.BadRequestError, litellm.AuthenticationError,
                litellm.NotFoundError) as e:
            raise LLMConfigError(str(e)) from e
        except Exception as e:  # rate limit, timeout, 5xx after retries/fallbacks
            raise LLMProviderError(str(e)) from e