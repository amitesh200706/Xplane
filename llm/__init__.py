import asyncio
from functools import cache

from .config import LLMSettings
from .prompts import build_explain_messages
from .provider import LLMConfigError, LLMError, LLMProviderError, complete

__all__ = ["explain_code_async", "LLMError", "LLMConfigError", "LLMProviderError"]

_settings = cache(LLMSettings.from_env)


async def explain_code_async(code: str, model: str | None = None, *, project_id=None,
                             source_path=None, start_line=None, end_line=None) -> str:
    from Rag.search import returnable_chunk

    settings = _settings()
    context = await asyncio.to_thread(returnable_chunk, code, project_id=project_id,
                                      source_path=source_path, start_line=start_line, end_line=end_line)
    return await complete(build_explain_messages(code, context), settings, model)
