"""Public API of the llm package (composition root).

    from llm import explain_code_async      # preferred in async FastAPI routes
    from llm import explain_code            # sync wrapper, keeps old call sites working
"""
from __future__ import annotations
import asyncio
from functools import lru_cache

from .config import LLMSettings
from .errors import LLMConfigError, LLMError, LLMProviderError
from .provider import LiteLLMProvider
from .service import CodeExplainer


@lru_cache(maxsize=1)
def get_explainer() -> CodeExplainer:
    from Rag.search import returnable_chunk  # lazy: loads embedding model + Qdrant
    return CodeExplainer(LiteLLMProvider(LLMSettings.from_env()), returnable_chunk)


async def explain_code_async(code: str, model: str | None = None) -> str:
    return await get_explainer().explain(code, model=model)


def explain_code(code: str, model: str | None = None) -> str:
    return asyncio.run(explain_code_async(code, model=model))


__all__ = ["explain_code", "explain_code_async", "get_explainer",
           "LLMError", "LLMConfigError", "LLMProviderError"]