"""Configuration: the ONLY place that reads environment variables."""
from __future__ import annotations
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMSettings:
    temperature: float = 0.5
    max_tokens: int = 4096
    timeout_s: float = 300.0
    num_retries: int = 1

    @classmethod
    def from_env(cls) -> "LLMSettings":
        from dotenv import load_dotenv
        load_dotenv()
        e = os.environ.get
        return cls(
            temperature=float(e("LLM_TEMPERATURE", cls.temperature)),
            max_tokens=int(e("LLM_MAX_TOKENS", cls.max_tokens)),
            timeout_s=float(e("LLM_TIMEOUT_S", cls.timeout_s)),
            num_retries=int(e("LLM_NUM_RETRIES", cls.num_retries)),
        )
