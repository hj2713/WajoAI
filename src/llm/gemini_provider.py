import json
import logging
import httpx
import config

logger = logging.getLogger("gemini_provider")

class GeminiProvider:
    """Google Gemini Model Provider supporting Gemini 2.5 Flash and 1.5 Flash."""

    def __init__(self, model_name: str, api_key: str):
        self.model_name = model_name or "gemini-2.5-flash"
        self.api_key = api_key or config.GEMINI_API_KEY

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Executes API call to Gemini REST API with native JSON response formatting."""
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is missing or empty in .env file.")

        models_to_try = list(dict.fromkeys([
            self.model_name,
            "gemini-2.5-flash-lite",
            "gemini-2.0-flash",
        ]))

        quota_exception = None
        last_exception = None

        for target_model in models_to_try:
            logger.info(f"Calling Gemini API using model '{target_model}'...")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent?key={self.api_key}"
            
            combined_text = f"SYSTEM INSTRUCTIONS:\n{system_prompt}\n\nUSER PROMPT & DATA:\n{user_prompt}"

            payload = {
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": combined_text}]
                    }
                ],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "temperature": 0.2
                }
            }

            try:
                response = httpx.post(url, json=payload, timeout=60.0)
                response.raise_for_status()
                data = response.json()
                
                candidates = data.get("candidates", [])
                if not candidates:
                    raise ValueError("No candidates returned from Gemini API.")
                    
                parts = candidates[0].get("content", {}).get("parts", [])
                if not parts:
                    raise ValueError("No text parts returned in Gemini response candidate.")
                    
                return parts[0].get("text", "")
            except httpx.HTTPStatusError as e:
                status_code = e.response.status_code
                error_body = e.response.text
                if status_code == 429:
                    logger.warning(f"Gemini API Quota Limit (429) on '{target_model}': {error_body}")
                    quota_exception = Exception(f"Gemini API Quota Exceeded (429) for {target_model}: {error_body}")
                else:
                    logger.warning(f"Gemini API Error ({status_code}) on '{target_model}': {error_body}")
                    last_exception = Exception(f"Gemini API Request failed ({status_code}): {error_body}")
            except Exception as e:
                logger.warning(f"Gemini Provider error with '{target_model}': {e}")
                last_exception = e

        # Prioritize quota exception if API key is valid but quota reached
        if quota_exception:
            raise quota_exception
        if last_exception:
            raise last_exception
        raise Exception("Failed to execute Gemini request on all attempted model endpoints.")
