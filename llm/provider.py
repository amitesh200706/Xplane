from .config import LLMSettings
from .models import get_provider_api_key


class LLMError(Exception):
    """Base error for LLM requests."""


class LLMConfigError(LLMError):
    """Invalid request, credentials or model."""


class LLMProviderError(LLMError):
    """Upstream provider failed after retries and fallbacks."""


async def complete(
    messages: list[dict[str, str]], settings: LLMSettings, model: str | None = None
) -> str:
    import litellm

    try:
        options = {}
        use_default_connection = not model or model == settings.model
        if model and (settings.api_key or settings.api_base):
            _, selected_provider, _, _ = litellm.get_llm_provider(model)
            if not use_default_connection:
                _, default_provider, _, _ = litellm.get_llm_provider(settings.model)
                use_default_connection = selected_provider == default_provider
            # LiteLLM reads the selected provider's key from the environment.
            if settings.api_key and use_default_connection and not get_provider_api_key(selected_provider):
                options["api_key"] = settings.api_key
        elif settings.api_key:
            options["api_key"] = settings.api_key
        if settings.api_base and use_default_connection:
            options["api_base"] = settings.api_base
        if settings.fallback_models:
            options["fallbacks"] = settings.fallback_models

        response = await litellm.acompletion(
            model=model or settings.model,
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
