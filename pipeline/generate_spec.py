#!/usr/bin/env python3
"""
CLI: Generate a mobile Change Spec from a Lovable diff JSON file using Gemini.

Always uses Gemini regardless of LLM_PROVIDER setting — keeps Claude tokens reserved
for MCP orchestration only.

Usage:
    python -m pipeline.generate_spec \
        --diff logs/input/diff_<hash>.json \
        --commit-hash <full_sha> \
        --commit-message "Renamed To Do to Pending"

Stdout: path to the saved change_spec JSON file.
Exit 0 on success, 1 on failure.
"""
import argparse
import json
import logging
import sys
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from src.llm.gemini_provider import GeminiProvider
from src.llm.provider_factory import get_llm_provider
from src.logger import setup_logging, AuditTracker

setup_logging()
logger = logging.getLogger("pipeline.generate_spec")

SYSTEM_PROMPT = """You are an expert Mobile Software Architect specializing in translating
web app changes (React + TypeScript + Tailwind from Lovable) into equivalent changes for a
React Native / Expo mobile app running in Replit.

Analyze the provided Lovable diff and generate a structured Change Spec JSON object with
EXACTLY these fields:

{
  "summary": "One-sentence description of the change",
  "intent": "The developer's goal inferred from the commit message and diff",
  "web_diff_summary": "High-level description of what changed in the web codebase",
  "mobile_adaptation_plan": "How to map web DOM/Tailwind structures to React Native primitives",
  "native_permissions": [],
  "file_actions": [
    {
      "path": "relative/path/in/replit/app",
      "action": "CREATE | MODIFY | DELETE",
      "description": "What to change and why"
    }
  ],
  "replit_prompt": "Natural language instruction to send to Replit Agent — must be complete and actionable on its own, describing every file change needed",
  "build_commands": ["npx tsc --noEmit"],
  "notes": "Any important caveats (e.g. backend files intentionally left unchanged)"
}

Return ONLY valid JSON. No markdown fences, no commentary outside the JSON.

Replit mobile app structure for reference:
- artifacts/taskflow/src/types/    → TypeScript type definitions
- artifacts/taskflow/src/pages/    → Screen components
- artifacts/taskflow/src/components/ → Reusable UI components
- lib/db/src/schema/               → Database schema (modify ONLY if diff requires it)
- artifacts/api-server/src/routes/ → API routes (modify ONLY if diff requires it)
"""


def _build_unified_diff(file_diff: dict) -> str:
    """Convert Lovable hunk format to a readable unified diff string."""
    lines = [f"--- {file_diff['file_path']}", f"+++ {file_diff['file_path']}"]
    for hunk in file_diff.get("hunks", []):
        lines.append(
            f"@@ -{hunk['oldStart']},{hunk['oldCount']} +{hunk['newStart']},{hunk['newCount']} @@"
        )
        for line in hunk.get("lines", []):
            prefix = {"context": " ", "remove": "-", "add": "+"}.get(line["type"], " ")
            lines.append(f"{prefix}{line['content']}")
    return "\n".join(lines)


def transform_diff(raw_diff: dict, commit_hash: str, commit_message: str) -> dict:
    """Transform Lovable get_diff response into ChangeSpecGenerator input format."""
    modified_files = [
        {
            "path": d["file_path"],
            "status": d["action"],
            "diff": _build_unified_diff(d),
        }
        for d in raw_diff.get("diffs", [])
    ]
    return {
        "project_id": config.LOVABLE_PROJECT_ID,
        "project_name": config.LOVABLE_PROJECT_NAME,
        "commit_hash": commit_hash,
        "user_prompt": commit_message,
        "modified_files": modified_files,
        "dependencies_added": [],
    }


def generate(lovable_input: dict) -> dict:
    """Call Gemini to produce the Change Spec, falling back to configured LLM_PROVIDER on quota errors."""
    user_content = f"""COMMIT: {lovable_input['commit_hash']} — "{lovable_input['user_prompt']}"

MODIFIED FILES ({len(lovable_input['modified_files'])} file(s)):
{json.dumps(lovable_input['modified_files'], indent=2)}

DEPENDENCIES ADDED: {json.dumps(lovable_input['dependencies_added'])}

Generate the mobile Change Spec JSON now."""

    # Prefer Gemini to save Claude tokens; fall back to configured provider on quota/auth failure
    providers_to_try = []
    if config.GEMINI_API_KEY:
        providers_to_try.append(("gemini-2.5-flash-lite (Gemini)", GeminiProvider(model_name="gemini-2.5-flash-lite", api_key=config.GEMINI_API_KEY)))
    try:
        providers_to_try.append((f"{config.LLM_PROVIDER} fallback", get_llm_provider()))
    except Exception as e:
        logger.warning(f"Could not initialize fallback provider: {e}")

    last_error = None
    for label, provider in providers_to_try:
        try:
            logger.info(f"Calling {label} for commit {lovable_input['commit_hash'][:8]}...")
            raw = provider.generate(system_prompt=SYSTEM_PROMPT, user_prompt=user_content)
            text = raw.strip()
            if text.startswith("```"):
                text = text.split("```", 1)[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.rsplit("```", 1)[0]
            spec = json.loads(text.strip())
            logger.info(f"Spec generated via {label}: {spec.get('summary')}")
            return spec
        except Exception as e:
            logger.warning(f"{label} failed: {e}")
            last_error = e

    raise RuntimeError(f"All providers failed. Last error: {last_error}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate mobile Change Spec from Lovable diff")
    parser.add_argument("--diff", required=True, help="Path to Lovable diff JSON file")
    parser.add_argument("--commit-hash", required=True, help="Full Lovable commit SHA")
    parser.add_argument("--commit-message", required=True, help="Lovable commit message")
    args = parser.parse_args()

    diff_path = Path(args.diff)
    if not diff_path.exists():
        logger.error(f"Diff file not found: {diff_path}")
        sys.exit(1)

    with open(diff_path) as f:
        raw_diff = json.load(f)

    lovable_input = transform_diff(raw_diff, args.commit_hash, args.commit_message)

    try:
        spec = generate(lovable_input)
    except Exception as e:
        logger.error(f"Spec generation failed: {e}")
        sys.exit(1)

    spec_path = AuditTracker.save_change_spec_artifact(args.commit_hash, spec)
    # Print path so Claude can read it
    print(spec_path)


if __name__ == "__main__":
    main()
