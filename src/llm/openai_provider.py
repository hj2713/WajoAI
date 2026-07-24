import logging
from typing import Optional
import config

logger = logging.getLogger("openai_provider")

class OpenAIProvider:
    """OpenAI Model Provider (GPT-4o, GPT-4-turbo, etc.)."""

    def __init__(self, model_name: str, api_key: str, base_url: Optional[str] = None):
        self.model_name = model_name or "gpt-4o"
        self.api_key = api_key or config.OPENAI_API_KEY
        self.base_url = base_url
        if self.api_key:
            try:
                import openai
                self.client = openai.OpenAI(api_key=self.api_key, base_url=self.base_url)
            except ImportError:
                logger.warning("openai package not installed. Run 'pip install openai' to use OpenAI provider.")
                self.client = None
        else:
            self.client = None

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not self.client:
            raise ValueError("OPENAI_API_KEY is missing or openai package is not installed.")
        
        logger.info(f"Calling OpenAI API using model '{self.model_name}'...")
        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            response_format={"type": "json_object"}
        )
        return response.choices[0].message.content
