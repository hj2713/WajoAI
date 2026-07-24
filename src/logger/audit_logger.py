import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

import config

# Create logs root directory and subdirectories
LOGS_DIR = config.BASE_DIR / "logs" if hasattr(config, "BASE_DIR") else Path(__file__).resolve().parent.parent.parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)
SPECS_DIR = LOGS_DIR / "specs"
SPECS_DIR.mkdir(exist_ok=True)
REPLIT_RESPONSES_DIR = LOGS_DIR / "replit_responses"
REPLIT_RESPONSES_DIR.mkdir(exist_ok=True)

EXECUTION_LOG_FILE = LOGS_DIR / "sync_execution.log"
ERROR_LOG_FILE = LOGS_DIR / "errors.log"

def setup_logging():
    """Sets up dual logging to stdout and persistent log files."""
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # Formatter
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)

    # File Handler - Execution Log
    file_handler = logging.FileHandler(EXECUTION_LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)

    # File Handler - Error Log
    error_file_handler = logging.FileHandler(ERROR_LOG_FILE, encoding="utf-8")
    error_file_handler.setFormatter(formatter)
    error_file_handler.setLevel(logging.ERROR)

    # Clear existing handlers to prevent duplication
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(error_file_handler)

class AuditTracker:
    """Manages audit trail artifacts, step tracking, and Replit build logs."""

    @staticmethod
    def save_change_spec_artifact(commit_hash: str, change_spec: Dict[str, Any]) -> str:
        """Saves the generated Change Spec JSON to logs/specs/ with timestamp and commit SHA."""
        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"change_spec_{timestamp_str}_{commit_hash[:8]}.json"
        file_path = SPECS_DIR / filename
        
        artifact_data = {
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "commit_hash": commit_hash,
            "change_spec": change_spec
        }

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(artifact_data, f, indent=2)
            
        logging.info(f"Saved Change Spec audit artifact: {file_path.relative_to(config.BASE_DIR if hasattr(config, 'BASE_DIR') else file_path.parent.parent.parent)}")
        return str(file_path)

    @staticmethod
    def save_replit_response_artifact(commit_hash: str, apply_results: Dict[str, Any], build_results: Dict[str, Any]) -> str:
        """Saves Replit file application results and build polling outputs to logs/replit_responses/."""
        timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"replit_response_{timestamp_str}_{commit_hash[:8]}.json"
        file_path = REPLIT_RESPONSES_DIR / filename

        artifact_data = {
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "commit_hash": commit_hash,
            "replit_repl_id": config.REPLIT_REPL_ID,
            "replit_title": config.REPLIT_TITLE,
            "apply_results": apply_results,
            "build_results": build_results
        }

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(artifact_data, f, indent=2)
            
        logging.info(f"Saved Replit response audit artifact: {file_path.relative_to(config.BASE_DIR if hasattr(config, 'BASE_DIR') else file_path.parent.parent.parent)}")
        return str(file_path)
