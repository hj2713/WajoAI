import json
import logging
import pytest
import config
from src.llm.gemini_provider import GeminiProvider

logger = logging.getLogger("test_gemini")

def test_gemini_api_connection():
    """Verifies that Gemini API responds when GEMINI_API_KEY is set."""
    api_key = config.GEMINI_API_KEY
    assert api_key, "GEMINI_API_KEY must be set in .env to run this test"

    provider = GeminiProvider(model_name="gemini-2.0-flash", api_key=api_key)
    
    system_prompt = "You are a test assistant. Respond ONLY with a valid JSON object: {\"status\": \"ok\", \"model\": \"gemini\"}"
    user_prompt = "Ping Gemini API"

    logger.info("Sending test request to Gemini API...")
    try:
        raw_response = provider.generate(system_prompt=system_prompt, user_prompt=user_prompt)
        assert raw_response, "Gemini API returned empty response"
        data = json.loads(raw_response.strip())
        logger.info(f"Gemini API Response: {data}")
        assert isinstance(data, dict), "Invalid JSON object returned by Gemini API"
        print("\n✅ Gemini API Connection Test Passed!")
    except Exception as e:
        if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
            logger.warning(f"⚠️ Gemini API Key reached Free Tier Rate/Quota Limit (429): {e}")
            pytest.skip("Gemini API Free Tier Quota Limit reached (429). Key is authenticated.")
        else:
            raise e

if __name__ == "__main__":
    test_gemini_api_connection()
