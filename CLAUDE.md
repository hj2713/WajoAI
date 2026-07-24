# CLAUDE.md - Lovable to Replit Synchronization Guidelines

This file serves as the system instruction manual for **Claude Code** to autonomously synchronize web application updates from **Lovable** to the mobile app repository in **Replit**.

---

## 🎯 Primary Purpose & System Roles
* **Lovable (Source Web App):** Hosts Web UI, Tailwind styling, React DOM components, state hooks, and feature prompts.
  * `project_id`: `612aee5d-4108-4fc0-ac79-ea7777cf1227`
  * `workspace_id`: `QfVmASOhWBwqtJhwVFcB`
  * `project_name`: `bluebird-task-flow` (`Blue Task Flow`)
* **Replit (Target Mobile App):** Hosts Mobile React Native / Expo UI views, safe areas, touch patterns, and native device permissions.
  * `replId`: `63ef2f5e-3bc4-4f36-8805-90ced671c41c`
  * `title`: `TaskFlow Manager`
* **Persistence & Audit:** State is tracked in `sync_state.json` and execution artifacts are stored under `logs/`.

---

## ⚙️ Pipeline Architecture

**Claude handles MCP only.** All spec generation, state management, and logging are handled by Python pipeline scripts to preserve Claude tokens.

```
Claude (MCP calls only)
  │
  ├─ mcp__lovable__list_edits     → get latest commit
  ├─ mcp__lovable__get_diff       → fetch raw diff
  │       │
  │       ▼
  │   [saves diff to logs/input/diff_<hash>.json]
  │       │
  │       ▼
  │   python -m pipeline.generate_spec   ← Gemini generates Change Spec
  │       │
  │       ▼
  │   [reads spec file printed by script]
  │       │
  ├─ mcp__replit__update_app_using_prompt  → apply changes
  ├─ mcp__replit__ask_question             → poll completion (30s intervals, max 10 tries)
  │       │
  │       ▼
  │   python -m pipeline.save_response    ← saves Replit response artifact
  │   python -m pipeline.state finalize   ← updates sync_state.json + logs
```

**Pipeline scripts** (never generate specs manually — always use these):
| Script | Purpose |
|--------|---------|
| `python -m pipeline.state check --commit-hash <sha>` | Dedup check — exits 1 if SYNCED or WORKING |
| `python -m pipeline.state lock --commit-hash <sha>` | Acquire WORKING lock |
| `python -m pipeline.generate_spec --diff <path> --commit-hash <sha> --commit-message "..."` | Gemini spec generation → prints spec file path |
| `python -m pipeline.save_response --commit-hash <sha> --phase <phase> --response '<json>'` | Save Replit response artifact → prints artifact path |
| `python -m pipeline.state finalize --commit-hash <sha> --success --summary "..." --spec-artifact <path> --replit-artifact <path>` | Mark COMPLETED |
| `python -m pipeline.state finalize --commit-hash <sha> --fail --error "..."` | Mark FAILED + append errors.log |

---

## 🔄 Execution Workflow (Follow This Exact Sequence)

Whenever the user asks to **"sync"**, **"sync Lovable to Replit"**, or **"check for updates"**:

### Stage 1: Dedup Check & Lock

1. Call `mcp__lovable__list_edits` (project `612aee5d-4108-4fc0-ac79-ea7777cf1227`, limit 1) to get latest commit SHA.
2. Run: `python -m pipeline.state check --commit-hash <latest_sha>`
   * Exit 1 = SYNCED or WORKING → **STOP** and report the printed message to user.
   * Exit 0 = NEW → continue.
3. Run: `python -m pipeline.state lock --commit-hash <latest_sha>`

### Stage 2: Fetch Diff (Lovable MCP)

1. Call `mcp__lovable__get_diff` with `project_id` and `sha=<latest_sha>` (use `base_sha=<last_synced_commit>` if available).
2. Save the raw diff JSON response to `logs/input/diff_<sha[:8]>.json`.

### Stage 3: Generate Change Spec (Claude inline analysis)

1. Read `logs/input/diff_<sha[:8]>.json`.
2. Analyze the diff directly — identify modified files, what changed, and how to adapt web patterns to React Native.
3. Write the spec JSON to `logs/specs/change_spec_<ts>_<sha[:8]>.json` using:
   ```
   python -m pipeline.save_spec \
     --commit-hash <full_sha> \
     --spec '<spec_json_string>'
   ```
   Script prints the saved file path.
4. Use `spec["replit_prompt"]` in Stage 4.

### Stage 4: Apply to Replit & Poll Completion (Replit MCP)

1. Call `mcp__replit__update_app_using_prompt` with:
   * `replId`: `63ef2f5e-3bc4-4f36-8805-90ced671c41c`
   * `changeDescription`: `spec["replit_prompt"]` (from the spec file)
2. **Poll for completion** using `mcp__replit__ask_question`:
   * Ask: `"Have the most recent changes been applied and is the build passing?"`
   * If `phase == "completed"` or response confirms success → proceed to Stage 5.
   * If `phase == "updating"` → wait 30 seconds and retry. Maximum 10 retries (5 minutes total).
   * If `phase == "failed"` or max retries exceeded → go to failure path in Stage 5.
3. Run `python -m pipeline.save_response --commit-hash <full_sha> --phase <phase> --response '<json_string>'`
   * Capture the printed artifact path.

### Stage 5: Finalize Persistence

**On Success:**
```
python -m pipeline.state finalize \
  --commit-hash <full_sha> \
  --success \
  --summary "<spec['summary']>" \
  --spec-artifact <spec_file_path> \
  --replit-artifact <response_artifact_path>
```

**On Failure:**
```
python -m pipeline.state finalize \
  --commit-hash <full_sha> \
  --fail \
  --error "<error description>"
```
Then report the exact failure step and error trace to the user.

---

## 📁 Key Files & Directories
* **[`sync_state.json`](sync_state.json):** Main persistence file — `status` / `active_commit_hash` / `last_synced_commit` / `history`.
* **[`logs/input/`](logs/input/):** Raw Lovable diff JSON files saved by Claude before spec generation.
* **[`logs/specs/`](logs/specs/):** Generated Change Spec JSON artifacts (produced by `pipeline/generate_spec.py`).
* **[`logs/replit_responses/`](logs/replit_responses/):** Replit poll response artifacts (produced by `pipeline/save_response.py`).
* **[`logs/sync_execution.log`](logs/sync_execution.log):** Step-by-step execution log (written by all pipeline scripts).
* **[`logs/errors.log`](logs/errors.log):** Failure-only error log (written by `pipeline/state.py finalize --fail`).
* **[`pipeline/generate_spec.py`](pipeline/generate_spec.py):** Gemini-powered spec generator CLI.
* **[`pipeline/state.py`](pipeline/state.py):** State check / lock / finalize CLI.
* **[`pipeline/save_response.py`](pipeline/save_response.py):** Replit response artifact saver CLI.
* **[`src/spec/change_spec_generator.py`](src/spec/change_spec_generator.py):** Core spec generation logic (used by `pipeline/generate_spec.py`).
* **[`src/llm/gemini_provider.py`](src/llm/gemini_provider.py):** Gemini REST API provider (httpx-based).
* **[`src/logger/audit_logger.py`](src/logger/audit_logger.py):** `AuditTracker` — saves spec and response artifacts.

---

## 🔒 sync_state.json Schema

```json
{
  "status": "COMPLETED | WORKING | FAILED",
  "active_commit_hash": null,
  "last_synced_commit": "<sha>",
  "last_synced_at": "<UTC ISO timestamp>",
  "history": [
    {
      "commit_hash": "<sha>",
      "timestamp": "<UTC ISO timestamp>",
      "status": "COMPLETED | FAILED",
      "summary": "<human-readable summary>",
      "change_spec_artifact": "logs/specs/change_spec_<ts>_<sha[:8]>.json",
      "replit_response_artifact": "logs/replit_responses/replit_response_<ts>_<sha[:8]>.json",
      "error_details": null,
      "lovable_project_id": "612aee5d-4108-4fc0-ac79-ea7777cf1227",
      "lovable_workspace_id": "QfVmASOhWBwqtJhwVFcB",
      "replit_repl_id": "63ef2f5e-3bc4-4f36-8805-90ced671c41c"
    }
  ]
}
```

# userEmail
The user's email address is hj2713@columbia.edu.
# currentDate
Today's date is 2026-07-23.
