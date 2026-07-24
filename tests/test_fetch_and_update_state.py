import asyncio
import json
import logging
from datetime import datetime, timezone
import pytest
import config
from src.clients.lovable_client import LovableClient

logger = logging.getLogger("test_fetch_and_update_state")

@pytest.mark.asyncio
async def test_fetch_details_from_lovable_and_update_sync_state():
    """
    Fetches real project details & recent commit metadata from Lovable via LovableClient (MCP),
    and updates sync_state.json with the fetched commit SHA, timestamp, and metadata while preserving history.
    """
    client = LovableClient(project_id=config.LOVABLE_PROJECT_ID)
    
    logger.info(f"Fetching details from Lovable via MCP for project_id={config.LOVABLE_PROJECT_ID}...")
    lovable_data = await client.fetch_recent_changes()
    
    assert lovable_data is not None, "Failed to fetch details from Lovable"
    assert "commit_hash" in lovable_data, "Fetched Lovable data missing commit_hash"
    
    fetched_commit = lovable_data.get("commit_hash")
    fetched_timestamp = lovable_data.get("timestamp", datetime.now(timezone.utc).isoformat())
    user_prompt = lovable_data.get("user_prompt", "Initial sync baseline")
    
    state_file = config.STATE_FILE_PATH
    existing_state = {"last_synced_commit": None, "last_synced_at": None, "history": []}
    if state_file.exists():
        try:
            with open(state_file, "r") as f:
                existing_state = json.load(f)
        except Exception:
            pass

    history = existing_state.get("history", [])
    existing_commits = [item.get("commit_hash") for item in history]
    
    if fetched_commit not in existing_commits:
        history.append({
            "commit_hash": fetched_commit,
            "timestamp": fetched_timestamp,
            "summary": f"Fetched from Lovable MCP: {user_prompt}",
            "lovable_project_id": config.LOVABLE_PROJECT_ID,
            "lovable_workspace_id": config.LOVABLE_WORKSPACE_ID,
            "replit_repl_id": config.REPLIT_REPL_ID
        })

    updated_state = {
        "last_synced_commit": fetched_commit,
        "last_synced_at": fetched_timestamp,
        "history": history
    }
    
    with open(state_file, "w") as f:
        json.dump(updated_state, f, indent=2)
        
    logger.info(f"Successfully updated {state_file.name} with details fetched from Lovable MCP.")
    
    with open(state_file, "r") as f:
        saved_data = json.load(f)
        
    assert saved_data.get("last_synced_commit") == fetched_commit
    assert saved_data.get("last_synced_at") == fetched_timestamp
    assert len(saved_data.get("history", [])) > 0
    
    print("\n✅ Successfully fetched details from Lovable via MCP and updated sync_state.json!")

if __name__ == "__main__":
    asyncio.run(test_fetch_details_from_lovable_and_update_sync_state())
