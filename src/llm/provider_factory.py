import logging
import config

from src.llm.anthropic_provider import AnthropicProvider
from src.llm.gemini_provider import GeminiProvider
from src.llm.openai_provider import OpenAIProvider
from src.llm.openrouter_provider import OpenRouterProvider

logger = logging.getLogger("provider_factory")

def get_llm_provider():
    """Factory function to instantiate the LLM provider configured in .env / config.py."""
    provider_type = (config.LLM_PROVIDER or "anthropic").lower()
    model_name = config.LLM_MODEL

    logger.info(f"Factory initializing Provider: '{provider_type}', Model: '{model_name}'")

    if provider_type == "anthropic":
        return AnthropicProvider(model_name=model_name, api_key=config.ANTHROPIC_API_KEY)
    elif provider_type == "gemini":
        return GeminiProvider(model_name=model_name, api_key=config.GEMINI_API_KEY)
    elif provider_type == "openai":
        return OpenAIProvider(model_name=model_name, api_key=config.OPENAI_API_KEY)
    elif provider_type == "openrouter":
        return OpenRouterProvider(model_name=model_name, api_key=config.OPENROUTER_API_KEY)
    else:
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{provider_type}'. Supported options: anthropic, gemini, openai, openrouter"
        )
