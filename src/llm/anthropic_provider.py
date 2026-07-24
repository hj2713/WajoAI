import logging
import anthropic
import config

logger = logging.getLogger("anthropic_provider")

class AnthropicProvider:
    """Anthropic Claude Model Provider."""

    def __init__(self, model_name: str, api_key: str):
        self.model_name = model_name or "claude-3-5-sonnet-20241022"
        self.api_key = api_key or config.ANTHROPIC_API_KEY
        self.client = anthropic.Anthropic(api_key=self.api_key) if self.api_key else None

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.client:
            raise ValueError("ANTHROPIC_API_KEY is missing or empty in .env file.")
        
        logger.info(f"Calling Anthropic API using model '{self.model_name}'...")
        response = self.client.messages.create(
            model=self.model_name,
            max_tokens=4000,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}]
        )
        return response.content[0].text
