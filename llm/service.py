"""Application service: orchestrates retrieval -> prompt -> provider.
Depends only on abstractions (constructor injection), so it is trivially testable.
"""
from __future__ import annotations
import asyncio
from typing import Callable

from .prompts import build_explain_messages
from .provider import LLMProvider

# Retriever = anything that maps code -> context string (e.g. Rag.search.returnable_chunk)
Retriever = Callable[[str], str]


class CodeExplainer:
    def __init__(self, provider: LLMProvider, retriever: Retriever):
        self._provider = provider
        self._retriever = retriever

    async def explain(self, code: str, model: str | None = None) -> str:
        # retriever is sync + hits Qdrant/embeddings: keep it off the event loop
        context = await asyncio.to_thread(self._retriever, code)
        return await self._provider.complete(build_explain_messages(code, context), model=model)