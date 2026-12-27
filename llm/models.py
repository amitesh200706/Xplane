import os
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv, set_key

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
PROVIDERS = ("anthropic", "deepseek", "gemini", "groq", "mistral", "openai", "ollama")
_key_lock = Lock()


def get_providers():
    return PROVIDERS


def get_provider_api_key(provider: str) -> str | None:
    return os.getenv(f"{provider.upper()}_API_KEY", "").strip() or None


def get_provider_api_base(provider: str) -> str | None:
    return os.getenv(f"{provider.upper()}_API_BASE", "").strip() or None


def save_provider_api_key(provider: str, api_key: str) -> None:
    if provider not in PROVIDERS or provider == "ollama":
        raise ValueError("This provider cannot accept an API key.")
    if not api_key or any(char in api_key for char in "\r\n\0"):
        raise ValueError("Enter a valid API key.")

    env_var_name = f"{provider.upper()}_API_KEY"
    with _key_lock:
        load_dotenv(ENV_FILE, interpolate=False)
        if get_provider_api_key(provider):
            return
        saved, _, _ = set_key(str(ENV_FILE), env_var_name, api_key)
        if not saved:
            raise OSError("Could not save the API key.")
        os.environ[env_var_name] = api_key


def get_chat_models(provider: str) -> list[str]:
    from litellm import get_valid_models, model_cost

    models = get_valid_models(custom_llm_provider=provider)
    return sorted({
        model for model in models
        if model_cost.get(model, {}).get("mode") == "chat"
    })
