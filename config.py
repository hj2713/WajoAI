import os
from pathlib import Path
from dotenv import load_dotenv

# Base Directory
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from .env file
load_dotenv()

# Lovable Project Parameters
LOVABLE_PROJECT_ID = os.getenv("LOVABLE_PROJECT_ID", "")
LOVABLE_WORKSPACE_ID = os.getenv("LOVABLE_WORKSPACE_ID", "")
LOVABLE_PROJECT_NAME = os.getenv("LOVABLE_PROJECT_NAME", "")
LOVABLE_DISPLAY_NAME = os.getenv("LOVABLE_DISPLAY_NAME", "")
LOVABLE_LIVE_URL = os.getenv("LOVABLE_LIVE_URL", "")
LOVABLE_EDITOR_URL = os.getenv("LOVABLE_EDITOR_URL", "")

# Lovable MCP Connection Parameters
LOVABLE_MCP_URL = os.getenv("LOVABLE_MCP_URL", "")
LOVABLE_MCP_COMMAND = os.getenv("LOVABLE_MCP_COMMAND", "")
LOVABLE_MCP_ARGS = os.getenv("LOVABLE_MCP_ARGS", "").split() if os.getenv("LOVABLE_MCP_ARGS") else []

# Replit Project Parameters
REPLIT_REPL_ID = os.getenv("REPLIT_REPL_ID", "")
REPLIT_TITLE = os.getenv("REPLIT_TITLE", "")
REPLIT_URL = os.getenv("REPLIT_URL", "")

# Replit MCP Connection Parameters
REPLIT_MCP_URL = os.getenv("REPLIT_MCP_URL", "")
REPLIT_MCP_COMMAND = os.getenv("REPLIT_MCP_COMMAND", "")
REPLIT_MCP_ARGS = os.getenv("REPLIT_MCP_ARGS", "").split() if os.getenv("REPLIT_MCP_ARGS") else []

# Model Agnostic LLM Parameters
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")  # anthropic, openai, gemini, openrouter
LLM_MODEL = os.getenv("LLM_MODEL", "claude-3-5-sonnet-20241022")

# API Credentials
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# Persistence
STATE_FILE_PATH = BASE_DIR / "sync_state.json"
