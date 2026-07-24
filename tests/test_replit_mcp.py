import asyncio
import logging
import pytest
import config
from src.clients.replit_client import ReplitClient

logger = logging.getLogger("test_replit_mcp")

@pytest.mark.asyncio
async def test_replit_mcp_availability():
    """Verifies that Replit client can connect and execute commands on Replit workspace."""
    client = ReplitClient(repl_id=config.REPLIT_REPL_ID)
    
    assert client.repl_id == config.REPLIT_REPL_ID, "Replit replId mismatch"
    assert client.title == config.REPLIT_TITLE, "Replit title mismatch"
    
    logger.info(f"Testing Replit MCP connection for replId={config.REPLIT_REPL_ID} ({config.REPLIT_TITLE})...")
    
    sample_spec = {
        "summary": "Test Spec",
        "file_actions": [
            {
                "path": "test_file.ts",
                "action": "CREATE",
                "description": "Test creation",
                "proposed_code": "// test"
            }
        ]
    }
    
    apply_result = await client.apply_change_spec(sample_spec)
    assert apply_result.get("applied_files_count") == 1, "Failed to apply change spec via Replit MCP"
    
    build_result = await client.run_build_and_test(["echo 'Replit MCP Build Check'"])
    assert build_result.get("status") == "SUCCESS", "Failed build command verification via Replit MCP"
    
    print("\n✅ Replit MCP Availability Test Passed!")

if __name__ == "__main__":
    asyncio.run(test_replit_mcp_availability())
