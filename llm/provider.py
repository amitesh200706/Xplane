from .config import LLMSettings
from .models import get_provider_api_key, get_provider_api_base


class LLMError(Exception):
    """Base error for LLM requests."""


class LLMConfigError(LLMError):
    """Invalid request, credentials or model."""


class LLMProviderError(LLMError):
    """Upstream provider failed."""


async def complete(
    messages: list[dict[str, str]], settings: LLMSettings, model: str
) -> str:
    import litellm

    try:
        options = {}

        _, selected_provider, _, _ = litellm.get_llm_provider(model)

        api_key = get_provider_api_key(selected_provider)

        if api_key:
            options["api_key"] = api_key

        api_base = get_provider_api_base(selected_provider)

        if api_base:
            options["api_base"] = api_base

        response = await litellm.acompletion(
            model=model,
            messages=messages,
            temperature=settings.temperature,
            drop_params=True,
            max_tokens=settings.max_tokens,
            timeout=settings.timeout_s,
            num_retries=settings.num_retries,
            **options,
        )
        return (response.choices[0].message.content or "").strip()
    except (litellm.BadRequestError, litellm.AuthenticationError, litellm.NotFoundError) as e:
        raise LLMConfigError(str(e)) from e
    except Exception as e:
        raise LLMProviderError(str(e)) from e
