"""Configuration: the ONLY place that reads environment variables."""
from __future__ import annotations
import os
from dataclasses import dataclass, field


def _csv(value: str | None) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()] if value else []


@dataclass(frozen=True)
class LLMSettings:
    # litellm model string: "gpt-4o", "anthropic/claude-sonnet-4-5",
    # "gemini/gemini-2.0-flash", "ollama/llama3", "azure/<deployment>", ...
    model: str = "gemini/gemini-2.5-flash"
    fallback_models: list[str] = field(default_factory=list)
    temperature: float = 0.2
    max_tokens: int = 1024
    timeout_s: float = 60.0
    num_retries: int = 2
    api_base: str | None = None   # e.g. http://localhost:11434 for Ollama / vLLM
    api_key: str | None = None    # optional; litellm also reads OPENAI_API_KEY etc.

    @classmethod
    def from_env(cls) -> "LLMSettings":
        from dotenv import load_dotenv
        load_dotenv()
        e = os.environ.get
        return cls(
            model=e("LLM_MODEL", cls.model),
            fallback_models=_csv(e("LLM_FALLBACK_MODELS")),
            temperature=float(e("LLM_TEMPERATURE", cls.temperature)),
            max_tokens=int(e("LLM_MAX_TOKENS", cls.max_tokens)),
            timeout_s=float(e("LLM_TIMEOUT_S", cls.timeout_s)),
            num_retries=int(e("LLM_NUM_RETRIES", cls.num_retries)),
            api_base=e("LLM_API_BASE"),
            api_key=e("LLM_API_KEY"),
        )