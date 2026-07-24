import asyncio
import logging
import pytest
import config
from src.clients.lovable_client import LovableClient

logger = logging.getLogger("test_lovable_mcp")

@pytest.mark.asyncio
async def test_lovable_mcp_availability():
    """Verifies that Lovable client can connect and query Lovable project parameters."""
    client = LovableClient(project_id=config.LOVABLE_PROJECT_ID)
    
    assert client.project_id == config.LOVABLE_PROJECT_ID, "Lovable project_id mismatch"
    assert client.workspace_id == config.LOVABLE_WORKSPACE_ID, "Lovable workspace_id mismatch"
    
    logger.info(f"Testing Lovable MCP connection for project_id={config.LOVABLE_PROJECT_ID}...")
    changes = await client.fetch_recent_changes()
    
    assert changes is not None, "Failed to fetch changes from Lovable MCP"
    assert "project_id" in changes, "Response missing project_id"
    assert "modified_files" in changes, "Response missing modified_files"
    
    print("\n✅ Lovable MCP Availability Test Passed!")

if __name__ == "__main__":
    asyncio.run(test_lovable_mcp_availability())
