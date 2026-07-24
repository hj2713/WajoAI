import asyncio
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src.clients import LovableClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("sync_state_from_lovable")

async def sync_state_from_lovable():
    logger.info("Initializing Lovable Client...")
    client = LovableClient(project_id=config.LOVABLE_PROJECT_ID)
    
    logger.info(f"Querying Lovable MCP for project: {config.LOVABLE_DISPLAY_NAME} ({config.LOVABLE_PROJECT_ID})...")
    lovable_data = await client.fetch_recent_changes()
    
    commit_sha = lovable_data.get("commit_hash", "HEAD")
    timestamp = lovable_data.get("timestamp", datetime.now(timezone.utc).isoformat())
    user_prompt = lovable_data.get("user_prompt", "Lovable workspace synchronization")
    
    state_file = config.STATE_FILE_PATH
    existing_state = {"last_synced_commit": None, "last_synced_at": None, "history": []}
    
    if state_file.exists():
        try:
            with open(state_file, "r") as f:
                existing_state = json.load(f)
        except Exception as e:
            logger.warning(f"Could not load existing state: {e}")

    history = existing_state.get("history", [])
    existing_commits = [item.get("commit_hash") for item in history]
    
    if commit_sha not in existing_commits:
        history.append({
            "commit_hash": commit_sha,
            "timestamp": timestamp,
            "summary": f"Synced from Lovable MCP: {user_prompt}",
            "lovable_project_id": config.LOVABLE_PROJECT_ID,
            "lovable_workspace_id": config.LOVABLE_WORKSPACE_ID,
            "replit_repl_id": config.REPLIT_REPL_ID
        })

    state_payload = {
        "last_synced_commit": commit_sha,
        "last_synced_at": timestamp,
        "history": history
    }

    with open(state_file, "w") as f:
        json.dump(state_payload, f, indent=2)
        
    logger.info(f"Updated {state_file.name} with commit SHA: '{commit_sha}' and timestamp: '{timestamp}' (total history records: {len(history)}).")

if __name__ == "__main__":
    asyncio.run(sync_state_from_lovable())
