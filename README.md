# Wajo.AI ⚡ Lovable ➔ Replit Mobile Synchronization System

An autonomous, model-agnostic synchronization bridge designed to seamlessly transform web UI, workflows, and frontend state updates from **Lovable** into native mobile app code in **Replit**.

---

## 📑 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [Architecture & Workflow](#-architecture--workflow)
- [Project Directory Structure](#-project-directory-structure)
- [Configuration & Environment Setup](#-configuration--environment-setup)
- [Execution Modes](#-execution-modes)
- [State Management & Concurrency Locking](#-state-management--concurrency-locking)
- [Logging & Audit Trail System](#-logging--audit-trail-system)
- [Testing Suite](#-testing-suite)
- [License](#-license)

---

## 🚀 Overview

Modern cross-platform development often involves clients maintaining a web interface on **Lovable** (React, Vite, Tailwind CSS, Supabase) while maintaining a mobile counterpart on **Replit** (React Native, Expo, Native UI views).

**Wajo.AI** automates this workflow:
1. Detects new commits/edits in Lovable via **Model Context Protocol (MCP)**.
2. Extracts web diffs, user prompts, and component modifications.
3. Invokes an LLM (Gemini 2.5/2.0 Flash, Claude 3.5 Sonnet, or GPT-4o) to compile a structured **Mobile Change Spec**.
4. Applies file creations, edits, and native permissions to Replit via **Replit MCP**.
---

## 📋 Prerequisites & Requirements

> [!IMPORTANT]
> To execute sync operations autonomously using **Claude Code**, this repository requires **Claude Code CLI** to be installed locally and authenticated to both **Lovable** and **Replit** OAuth MCP integrations.

1. **Claude Code CLI Setup:**
   - Install **Claude Code CLI** globally on your machine:
     ```bash
     npm install -g @anthropic-ai/claude-code
     ```
   - Launch Claude Code inside this repository directory:
     ```bash
     cd Wajo.AI
     claude
     ```

2. **Authenticated OAuth MCP Integrations:**
   - Ensure your Claude environment is authorized and authenticated with:
     - **Lovable MCP Integration:** Authenticated for Lovable project `612aee5d-4108-4fc0-ac79-ea7777cf1227` (`Blue Task Flow`).
     - **Replit MCP Integration:** Authenticated for Replit workspace `63ef2f5e-3bc4-4f36-8805-90ced671c41c` (`TaskFlow Manager`).
   - Claude Code uses these authenticated OAuth MCP integrations to read Lovable diffs, modify Replit mobile files, and poll terminal build statuses natively.

3. **Python 3.10+ Environment:**
   - Required for running background pipeline state trackers (`pipeline.state`, `pipeline.generate_spec`, `pipeline.save_response`).

---

## ✨ Key Features

- **🤖 Model-Agnostic Spec Generator:** Switch effortlessly between **Gemini 2.5 Flash**, **Claude 3.5 Sonnet**, **OpenAI GPT-4o**, or **OpenRouter** by updating one `.env` variable (`LLM_PROVIDER`).
- **🔒 Deduplication & Concurrency Lock:** Uses a state-locking mechanism (`WORKING`, `COMPLETED`, `FAILED`) in `sync_state.json` to prevent duplicate runs or overlapping builds.
- **⚡ Granular Sync Execution:** Processes Lovable edits commit-by-commit (1 Lovable Commit = 1 Change Spec), ensuring complete fidelity and isolation.
- **🛡️ Self-Healing & Failure Auditing:** Automatically logs execution steps, error tracebacks, Change Spec JSON artifacts, and Replit build logs under `logs/`.
- **🛠️ Dual Runner Support:** Can be executed autonomously via Python CLI (`main.py --watch`), or invoked interactively through **Claude Code** via [`CLAUDE.md`](CLAUDE.md).

---

## 🏗️ Architecture & Workflow

```mermaid
flowchart TD
    subgraph Lovable ["1. Lovable (Web Source)"]
        L_Edit[User Edits Web App in Lovable] -->|Pushes Commit / Event| L_MCP[Lovable MCP Server]
    end

    subgraph Agent ["2. Wajo.AI Sync Agent"]
        L_MCP -->|Read Diff & Prompt| StateCheck{Dedup Check & Lock?}
        StateCheck -->|New Commit| Lock[Set status: WORKING in sync_state.json]
        Lock --> LLM[LLM Spec Generator: Gemini / Claude / GPT]
        LLM --> SpecArtifact[Save Change Spec Artifact logs/specs/]
    end

    subgraph Replit ["3. Replit (Mobile App Target)"]
        SpecArtifact -->|Apply File Edits & Code| R_MCP[Replit MCP Server]
        R_MCP -->|Run Terminal Commands| R_Build[Replit Compile & Lint Check]
        R_Build -->|Poll Status 30-45s| Poller{Build Passed?}
        Poller -->|Success| SaveSuccess[Update sync_state.json status: COMPLETED]
        Poller -->|Failed| SaveFailed[Log Error & Update status: FAILED]
    end
```

---

## 📁 Project Directory Structure

```
Wajo.AI/
├── .env.example               # Template for environment variables and API keys
├── .gitignore                  # Git exclusion rules for secrets, virtualenvs, and logs
├── requirements.txt            # Python dependencies (anthropic, openai, mcp, httpx, pytest)
├── sync_state.json             # Core persistence file tracking last synced SHA, status, and history
├── main.py                     # Main CLI runner entry point
├── config.py                   # Environment configuration loader
├── CLAUDE.md                   # System instruction manual for Claude Code CLI
│
├── src/                        # Core Application Source Code
│   ├── agent/
│   │   ├── __init__.py
│   │   └── sync_agent.py       # Main sync workflow execution logic
│   ├── clients/
│   │   ├── __init__.py
│   │   ├── lovable_client.py   # Lovable MCP client wrapper
│   │   └── replit_client.py    # Replit MCP client wrapper
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── provider_factory.py # Model provider factory
│   │   ├── gemini_provider.py  # Google Gemini 2.5/2.0 Flash provider
│   │   ├── anthropic_provider.py # Anthropic Claude provider
│   │   ├── openai_provider.py  # OpenAI provider
│   │   └── openrouter_provider.py # OpenRouter provider
│   ├── logger/
│   │   ├── __init__.py
│   │   └── audit_logger.py     # Persistent log & artifact manager
│   └── spec/
│       ├── __init__.py
│       └── change_spec_generator.py # Change Spec compiler
│
├── pipeline/                   # Helper CLI scripts for step-by-step modular pipeline
│   ├── state.py                # State check/lock/finalize helper
│   ├── save_spec.py            # Spec artifact saver
│   ├── save_response.py        # Replit response artifact saver
│   └── generate_spec.py        # Standalone spec generator CLI
│
├── tests/                      # Automated Test Suite
│   ├── __init__.py
│   ├── test_gemini.py          # Gemini API integration test
│   ├── test_lovable_mcp.py     # Lovable MCP connection test
│   ├── test_replit_mcp.py      # Replit MCP connection test
│   └── test_fetch_and_update_state.py # End-to-end state update test
│
└── logs/                       # Persistent Audit & Execution Artifacts
    ├── sync_execution.log      # Complete execution run log
    ├── errors.log              # Failure-only traceback log
    ├── specs/                  # Timestamped Change Spec JSON archives
    └── replit_responses/       # Timestamped Replit build response archives
```

---

## ⚙️ Configuration & Environment Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/himanshujhawar0/Wajo.AI.git
   cd Wajo.AI
   ```

2. **Create Python Virtual Environment & Install Dependencies:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables:**
   Copy `.env.example` to `.env` and fill in your target IDs and active API key:
   ```bash
   cp .env.example .env
   ```

   **Sample `.env` configuration:**
   ```ini
   # Lovable Project Parameters
   LOVABLE_PROJECT_ID=612aee5d-4108-4fc0-ac79-ea7777cf1227
   LOVABLE_WORKSPACE_ID=QfVmASOhWBwqtJhwVFcB
   LOVABLE_PROJECT_NAME=bluebird-task-flow
   LOVABLE_DISPLAY_NAME=Blue Task Flow
   LOVABLE_LIVE_URL=https://bluebird-task-flow.lovable.app
   LOVABLE_EDITOR_URL=https://lovable.dev/projects/612aee5d-4108-4fc0-ac79-ea7777cf1227

   # Replit Project Parameters
   REPLIT_REPL_ID=63ef2f5e-3bc4-4f36-8805-90ced671c41c
   REPLIT_TITLE=TaskFlow Manager
   REPLIT_URL=https://replit.com/@himanshujhawar0/TaskFlow-Manager

   # Active Model Configuration (anthropic, gemini, openai, openrouter)
   LLM_PROVIDER=gemini
   LLM_MODEL=gemini-2.5-flash

   # API Credentials
   GEMINI_API_KEY=your-gemini-api-key
   ANTHROPIC_API_KEY=your-anthropic-api-key
   OPENAI_API_KEY=your-openai-api-key
   ```

---

## 💻 Execution Modes

### Mode 1: Single Sync Run
Executes a single check pass. Reads state, queries Lovable, compiles spec, applies to Replit, and updates `sync_state.json`:
```bash
python main.py
```

### Mode 2: Dry Run (Preview Mode)
Queries Lovable and generates the Mobile Change Spec without making edits to Replit:
```bash
python main.py --dry-run
```

### Mode 3: Autonomous Watch Daemon
Runs continuously in the background, checking Lovable every N seconds for new commits:
```bash
# Check every 60 seconds (default)
python main.py --watch

# Custom check interval (e.g., check every 30 seconds)
python main.py --watch --interval 30
```

---

## 🔒 State Management & Concurrency Locking

State is maintained in [`sync_state.json`](sync_state.json):

```json
{
  "status": "COMPLETED",
  "active_commit_hash": null,
  "last_synced_commit": "880c489d8301e92143ebe326ee37c513b590de76",
  "last_synced_at": "2026-07-24T03:38:38.990867+00:00",
  "history": [
    {
      "commit_hash": "880c489d8301e92143ebe326ee37c513b590de76",
      "timestamp": "2026-07-24T03:38:38.990867+00:00",
      "status": "COMPLETED",
      "summary": "Added delete button to task items",
      "change_spec_artifact": "logs/specs/change_spec_20260724_033614_880c489d.json",
      "replit_response_artifact": "logs/replit_responses/replit_response_20260724_033739_880c489d.json",
      "lovable_project_id": "612aee5d-4108-4fc0-ac79-ea7777cf1227",
      "replit_repl_id": "63ef2f5e-3bc4-4f36-8805-90ced671c41c"
    }
  ]
}
```

---

## 📊 Logging & Audit Trail System

Every execution run records structured artifacts under `logs/`:

- **[`logs/sync_execution.log`](logs/sync_execution.log):** Real-time execution log.
- **[`logs/errors.log`](logs/errors.log):** Failure error log with full stack traces.
- **[`logs/specs/`](logs/specs/):** Full JSON payload of generated Mobile Change Specs.
- **[`logs/replit_responses/`](logs/replit_responses/):** Full JSON payload of Replit MCP file actions and terminal build polling verification.

---

## 🧪 Testing Suite

Run the automated pytest suite to verify Model Providers, MCP Clients, and State Persistence:

```bash
# Run all tests
pytest -v -s

# Run specific integration tests
pytest tests/test_gemini.py -v -s
pytest tests/test_lovable_mcp.py -v -s
pytest tests/test_replit_mcp.py -v -s
pytest tests/test_fetch_and_update_state.py -v -s
```

---

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.
