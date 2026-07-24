import argparse
import asyncio
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Dict, Any, Optional

import config
from src.clients import LovableClient, ReplitClient
from src.spec import ChangeSpecGenerator
from src.logger import AuditTracker

logger = logging.getLogger("sync_agent")

class LovableReplitSyncAgent:
    """Manual Sync Agent orchestrating code synchronization between Lovable and Replit."""

    def __init__(self):
        self.lovable_client = LovableClient()
        self.spec_generator = ChangeSpecGenerator()
        self.replit_client = ReplitClient()
        self.state_file = config.STATE_FILE_PATH

    def load_state(self) -> Dict[str, Any]:
        """Loads sync persistence state from sync_state.json."""
        if self.state_file.exists():
            try:
                with open(self.state_file, "r") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read state file: {e}")
        return {"last_synced_commit": None, "last_synced_at": None, "history": []}

    def save_state(self, commit_hash: str, spec_summary: str, step_status: str, spec_file: Optional[str] = None, response_file: Optional[str] = None, error_details: Optional[str] = None):
        """Saves updated sync execution metadata and audit file references to sync_state.json."""
        state = self.load_state()
        now_utc = datetime.now(timezone.utc).isoformat()
        state["last_synced_commit"] = commit_hash
        state["last_synced_at"] = now_utc

        history = state.get("history", [])
        
        entry = {
            "commit_hash": commit_hash,
            "timestamp": now_utc,
            "summary": spec_summary,
            "step_status": step_status,
            "change_spec_artifact": spec_file,
            "replit_response_artifact": response_file,
            "error_details": error_details,
            "lovable_project_id": config.LOVABLE_PROJECT_ID,
            "lovable_workspace_id": config.LOVABLE_WORKSPACE_ID,
            "replit_repl_id": config.REPLIT_REPL_ID
        }

        # Update existing record or append new
        existing_commits = [item.get("commit_hash") for item in history]
        if commit_hash in existing_commits:
            idx = existing_commits.index(commit_hash)
            history[idx] = entry
        else:
            history.append(entry)

        state["history"] = history

        with open(self.state_file, "w") as f:
            json.dump(state, f, indent=2)
        logger.info(f"Updated sync state saved to {self.state_file.name}")

    async def run_sync(self, dry_run: bool = False):
        """Executes full sync workflow with step tracking, failure catching, and audit trail saving."""
        logger.info("=" * 60)
        logger.info("  LOVABLE TO REPLIT SYNC AGENT")
        logger.info("=" * 60)
        
        logger.info(f"Target Lovable Project: {config.LOVABLE_DISPLAY_NAME} ({config.LOVABLE_PROJECT_NAME})")
        logger.info(f"Lovable Project ID: {config.LOVABLE_PROJECT_ID}")
        logger.info(f"Lovable Workspace ID: {config.LOVABLE_WORKSPACE_ID}")
        logger.info(f"Lovable Editor URL: {config.LOVABLE_EDITOR_URL}")
        logger.info(f"Target Replit Project: {config.REPLIT_TITLE}")
        logger.info(f"Replit Repl ID: {config.REPLIT_REPL_ID}")
        logger.info(f"Replit URL: {config.REPLIT_URL}")
        logger.info("-" * 60)

        state = self.load_state()
        last_commit = state.get("last_synced_commit")
        logger.info(f"Last Synced Commit: {last_commit or 'None (Initial Run)'}")

        current_step = "STEP_1_FETCH_LOVABLE"
        fetched_commit = "UNKNOWN"

        try:
            # Step 1: Fetch recent changes from Lovable MCP
            logger.info("\n[STEP 1/4] Fetching recent changes from Lovable MCP...")
            lovable_changes = await self.lovable_client.fetch_recent_changes(since_commit=last_commit)
            fetched_commit = lovable_changes.get('commit_hash', 'HEAD')
            
            if last_commit and fetched_commit == last_commit:
                logger.info(f"✅ [NO DUP] Latest commit '{fetched_commit}' has already been synced to Replit. Skipping execution.")
                return

            # Step 2: Generate Mobile Change Spec via active LLM Provider
            current_step = "STEP_2_GENERATE_SPEC"
            logger.info(f"\n[STEP 2/4] Generating Mobile Change Spec using {config.LLM_PROVIDER.upper()} ({config.LLM_MODEL})...")
            change_spec = self.spec_generator.generate_spec(lovable_changes)
            
            # Save Change Spec JSON artifact to logs/specs/
            spec_file_path = AuditTracker.save_change_spec_artifact(fetched_commit, change_spec)
            
            print("\n" + "=" * 30 + " GENERATED CHANGE SPEC " + "=" * 30)
            print(json.dumps(change_spec, indent=2))
            print("=" * 83 + "\n")

            if dry_run:
                logger.info("[DRY RUN COMPLETE] Specified --dry-run. Skipping application to Replit.")
                return

            # Step 3: Apply Change Spec to Replit workspace via Replit MCP
            current_step = "STEP_3_REPLIT_APPLY"
            logger.info("[STEP 3/4] Applying Change Spec to Replit app workspace...")
            apply_results = await self.replit_client.apply_change_spec(change_spec)
            logger.info(f"Successfully applied {apply_results.get('applied_files_count')} file actions in Replit.")

            # Step 4: Execute Replit build & verify commands via Replit MCP
            current_step = "STEP_4_REPLIT_BUILD"
            logger.info("\n[STEP 4/4] Triggering Replit build & validation tools...")
            build_cmds = change_spec.get("build_commands", ["npm run build"])
            build_results = await self.replit_client.run_build_and_test(build_cmds)
            
            # Save Replit Response JSON artifact to logs/replit_responses/
            response_file_path = AuditTracker.save_replit_response_artifact(fetched_commit, apply_results, build_results)

            if build_results.get("status") == "SUCCESS":
                logger.info("\n✅ [SYNC COMPLETE] All changes successfully applied and built on Replit!")
                self.save_state(
                    commit_hash=fetched_commit,
                    spec_summary=change_spec.get("summary", "Lovable sync"),
                    step_status="SUCCESS",
                    spec_file=spec_file_path,
                    response_file=response_file_path
                )
            else:
                logger.error("\n❌ [SYNC ERROR] Replit build failed. Review build output logs.")
                self.save_state(
                    commit_hash=fetched_commit,
                    spec_summary=change_spec.get("summary", "Lovable sync"),
                    step_status=f"FAILED_AT_{current_step}",
                    spec_file=spec_file_path,
                    response_file=response_file_path,
                    error_details="Replit build command execution failed."
                )

        except Exception as e:
            logger.error(f"❌ [PIPELINE FAILURE] Execution failed at step '{current_step}': {e}", exc_info=True)
            self.save_state(
                commit_hash=fetched_commit,
                spec_summary="Failed sync attempt",
                step_status=f"FAILED_AT_{current_step}",
                error_details=str(e)
            )
            raise e

    async def run_watch_mode(self, interval_seconds: int = 60, dry_run: bool = False):
        """Continuously monitors Lovable for changes every interval_seconds and executes sync."""
        logger.info(f"🚀 Starting Autonomous Sync Agent in WATCH MODE (Polling interval: {interval_seconds}s)")
        logger.info("Press Ctrl+C to stop.\n")
        try:
            while True:
                try:
                    await self.run_sync(dry_run=dry_run)
                except Exception as e:
                    logger.error(f"Error during sync cycle: {e}")
                logger.info(f" Sleeping for {interval_seconds} seconds before next check...\n")
                await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            logger.info("Watch mode stopped.")
