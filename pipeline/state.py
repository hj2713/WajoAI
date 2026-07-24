#!/usr/bin/env python3
"""
CLI: Manage sync_state.json for the Lovable→Replit sync pipeline.

Subcommands
-----------
check    --commit-hash <hash>
    Prints "SYNCED", "WORKING", or "NEW" and a reason message.
    Exits 1 when Claude should stop (SYNCED or WORKING), 0 when NEW.

lock     --commit-hash <hash>
    Sets status=WORKING and active_commit_hash. Exits 1 on conflict.

finalize --commit-hash <hash> (--success | --fail)
         [--summary "..."] [--spec-artifact <path>] [--replit-artifact <path>]
         [--error "..."]
    Updates sync_state.json and appends to history.
    Exits 1 on failure finalization (so callers can detect it).

Usage examples:
    python -m pipeline.state check   --commit-hash abc123
    python -m pipeline.state lock    --commit-hash abc123
    python -m pipeline.state finalize --commit-hash abc123 --success \
        --summary "Renamed To Do to Pending" \
        --spec-artifact logs/specs/change_spec_....json \
        --replit-artifact logs/replit_responses/replit_response_....json
    python -m pipeline.state finalize --commit-hash abc123 --fail \
        --error "Replit build timed out after 5 minutes"
"""
import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src.logger import setup_logging

setup_logging()
logger = logging.getLogger("pipeline.state")

STATE_FILE = config.STATE_FILE_PATH
ERROR_LOG = Path(config.BASE_DIR) / "logs" / "errors.log"


# ─── State I/O ────────────────────────────────────────────────────────────────

def _read() -> dict:
    if STATE_FILE.exists():
        with open(STATE_FILE) as f:
            return json.load(f)
    return {
        "status": "COMPLETED",
        "active_commit_hash": None,
        "last_synced_commit": None,
        "last_synced_at": None,
        "history": [],
    }


def _write(state: dict) -> None:
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def _append_error(commit_hash: str, error: str) -> None:
    ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(ERROR_LOG, "a") as f:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "commit_hash": commit_hash,
            "error": error,
        }
        f.write(json.dumps(entry) + "\n")


# ─── Subcommand handlers ──────────────────────────────────────────────────────

def cmd_check(commit_hash: str) -> int:
    state = _read()
    if state.get("last_synced_commit") == commit_hash and state.get("status") == "COMPLETED":
        print("SYNCED")
        print("No new changes detected. Workspace is fully in sync.")
        return 1
    if state.get("status") == "WORKING" and state.get("active_commit_hash") == commit_hash:
        print("WORKING")
        print(f"A sync is already in progress for commit {commit_hash}.")
        return 1
    print("NEW")
    print(f"Commit {commit_hash} is ready to sync.")
    return 0


def cmd_lock(commit_hash: str) -> int:
    state = _read()
    # Recheck inside lock to avoid race
    if state.get("last_synced_commit") == commit_hash and state.get("status") == "COMPLETED":
        logger.warning(f"Commit {commit_hash} already synced — aborting lock.")
        print("ALREADY_SYNCED")
        return 1
    if state.get("status") == "WORKING" and state.get("active_commit_hash") == commit_hash:
        logger.warning(f"Lock already held for {commit_hash}.")
        print("ALREADY_LOCKED")
        return 1

    state["status"] = "WORKING"
    state["active_commit_hash"] = commit_hash
    _write(state)
    logger.info(f"State locked — WORKING on commit {commit_hash}")
    print("LOCKED")
    return 0


def cmd_finalize(
    commit_hash: str,
    success: bool,
    summary: str | None,
    spec_artifact: str | None,
    replit_artifact: str | None,
    error: str | None,
) -> int:
    state = _read()
    now = datetime.now(timezone.utc).isoformat()

    history: list = state.get("history", [])
    # Update existing record if same commit already in history
    existing_idx = next(
        (i for i, h in enumerate(history) if h.get("commit_hash") == commit_hash), None
    )

    if success:
        state["status"] = "COMPLETED"
        state["active_commit_hash"] = None
        state["last_synced_commit"] = commit_hash
        state["last_synced_at"] = now

        entry = {
            "commit_hash": commit_hash,
            "timestamp": now,
            "status": "COMPLETED",
            "summary": summary or "Sync completed",
            "change_spec_artifact": spec_artifact,
            "replit_response_artifact": replit_artifact,
            "error_details": None,
            "lovable_project_id": config.LOVABLE_PROJECT_ID,
            "lovable_workspace_id": config.LOVABLE_WORKSPACE_ID,
            "replit_repl_id": config.REPLIT_REPL_ID,
        }
        if existing_idx is not None:
            history[existing_idx] = entry
        else:
            history.append(entry)

        state["history"] = history
        _write(state)
        logger.info(f"Sync COMPLETED for commit {commit_hash}")
        print("COMPLETED")
        return 0

    else:
        error_msg = error or "Unknown error"
        state["status"] = "FAILED"
        entry = {
            "commit_hash": commit_hash,
            "timestamp": now,
            "status": "FAILED",
            "summary": summary or "Sync failed",
            "change_spec_artifact": spec_artifact,
            "replit_response_artifact": replit_artifact,
            "error_details": error_msg,
            "lovable_project_id": config.LOVABLE_PROJECT_ID,
            "lovable_workspace_id": config.LOVABLE_WORKSPACE_ID,
            "replit_repl_id": config.REPLIT_REPL_ID,
        }
        if existing_idx is not None:
            history[existing_idx] = entry
        else:
            history.append(entry)

        state["history"] = history
        _write(state)
        _append_error(commit_hash, error_msg)
        logger.error(f"Sync FAILED for commit {commit_hash}: {error_msg}")
        print("FAILED")
        return 1


# ─── CLI entry point ──────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Sync state manager for Lovable→Replit pipeline")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    # check
    p_check = sub.add_parser("check", help="Check if commit needs syncing")
    p_check.add_argument("--commit-hash", required=True)

    # lock
    p_lock = sub.add_parser("lock", help="Acquire working lock for a commit")
    p_lock.add_argument("--commit-hash", required=True)

    # finalize
    p_fin = sub.add_parser("finalize", help="Mark sync as completed or failed")
    p_fin.add_argument("--commit-hash", required=True)
    group = p_fin.add_mutually_exclusive_group(required=True)
    group.add_argument("--success", action="store_true")
    group.add_argument("--fail", action="store_true")
    p_fin.add_argument("--summary")
    p_fin.add_argument("--spec-artifact")
    p_fin.add_argument("--replit-artifact")
    p_fin.add_argument("--error")

    args = parser.parse_args()

    if args.subcommand == "check":
        sys.exit(cmd_check(args.commit_hash))

    elif args.subcommand == "lock":
        sys.exit(cmd_lock(args.commit_hash))

    elif args.subcommand == "finalize":
        sys.exit(
            cmd_finalize(
                commit_hash=args.commit_hash,
                success=args.success,
                summary=args.summary,
                spec_artifact=args.spec_artifact,
                replit_artifact=args.replit_artifact,
                error=args.error,
            )
        )


if __name__ == "__main__":
    main()
