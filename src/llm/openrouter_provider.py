import logging
from src.llm.openai_provider import OpenAIProvider
import config

logger = logging.getLogger("openrouter_provider")

class OpenRouterProvider(OpenAIProvider):
    """OpenRouter Provider supporting any open or proprietary model."""

    def __init__(self, model_name: str, api_key: str):
        super().__init__(
            model_name=model_name or "deepseek/deepseek-chat",
            api_key=api_key or config.OPENROUTER_API_KEY,
            base_url="https://openrouter.ai/api/v1"
        )
