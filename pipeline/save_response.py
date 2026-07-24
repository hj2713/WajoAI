#!/usr/bin/env python3
"""
CLI: Save a Replit poll/response payload to logs/replit_responses/ and print the file path.

Claude calls this after receiving a response from mcp__replit__ask_question or
mcp__replit__update_app_using_prompt so the response is persisted in the audit trail.

Usage:
    python -m pipeline.save_response \
        --commit-hash <full_sha> \
        --phase <updating|completed|failed> \
        --response '{"phase":"completed","response":"Changes applied successfully"}'

Stdout: path to the saved artifact file.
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
logger = logging.getLogger("pipeline.save_response")

RESPONSES_DIR = Path(config.BASE_DIR) / "logs" / "replit_responses"


def save(commit_hash: str, phase: str, response_payload: dict) -> str:
    RESPONSES_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"replit_response_{ts}_{commit_hash[:8]}.json"
    file_path = RESPONSES_DIR / filename

    artifact = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "commit_hash": commit_hash,
        "phase": phase,
        "replit_repl_id": config.REPLIT_REPL_ID,
        "replit_title": config.REPLIT_TITLE,
        "response": response_payload,
    }

    with open(file_path, "w") as f:
        json.dump(artifact, f, indent=2)

    logger.info(f"Saved Replit response artifact: {file_path.name}")
    return str(file_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Save Replit response artifact")
    parser.add_argument("--commit-hash", required=True, help="Full Lovable commit SHA")
    parser.add_argument(
        "--phase",
        required=True,
        choices=["updating", "completed", "failed", "paused"],
        help="Replit agent phase",
    )
    parser.add_argument(
        "--response",
        required=True,
        help="JSON string of Replit response payload",
    )
    args = parser.parse_args()

    try:
        payload = json.loads(args.response)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in --response: {e}")
        sys.exit(1)

    path = save(args.commit_hash, args.phase, payload)
    print(path)


if __name__ == "__main__":
    main()
