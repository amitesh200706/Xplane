class LLMError(Exception):
    """Base class. Callers (FastAPI routes) catch only this, never litellm types."""

class LLMConfigError(LLMError):
    """Missing/invalid configuration (bad model string, no API key)."""

class LLMProviderError(LLMError):
    """Upstream provider failed after retries/fallbacks."""