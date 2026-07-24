#!/usr/bin/env python3
"""
Dashboard backend for the Lovable → Replit sync pipeline.

Endpoints:
  GET  /                    → dashboard HTML
  GET  /api/state           → sync_state.json contents
  GET  /api/logs            → last N lines of sync_execution.log
  GET  /api/specs           → list of saved change spec files
  GET  /api/specs/{name}    → read a specific spec file
  POST /api/sync            → spawn `claude -p "sync"` and stream output via SSE
  GET  /api/sync/stream     → SSE stream of latest sync run output

Run:
  venv/bin/python dashboard_server.py
  open http://localhost:8765
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
SYNC_STATE = ROOT / "sync_state.json"
EXEC_LOG = ROOT / "logs" / "sync_execution.log"
SPECS_DIR = ROOT / "logs" / "specs"
RESPONSES_DIR = ROOT / "logs" / "replit_responses"

app = FastAPI(title="Wajo.AI Sync Dashboard")

# ---------------------------------------------------------------------------
# In-memory store for the active sync process output
# ---------------------------------------------------------------------------
_sync_output_lines: list[str] = []
_sync_running = False


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------

@app.get("/api/state")
def get_state():
    if not SYNC_STATE.exists():
        return JSONResponse({"status": "UNKNOWN", "history": []})
    return JSONResponse(json.loads(SYNC_STATE.read_text()))


@app.get("/api/logs")
def get_logs(lines: int = 200):
    if not EXEC_LOG.exists():
        return JSONResponse({"lines": []})
    all_lines = EXEC_LOG.read_text(errors="replace").splitlines()
    return JSONResponse({"lines": all_lines[-lines:]})


@app.get("/api/specs")
def list_specs():
    if not SPECS_DIR.exists():
        return JSONResponse({"specs": []})
    specs = sorted(SPECS_DIR.glob("*.json"), reverse=True)
    result = []
    for p in specs[:20]:
        try:
            data = json.loads(p.read_text())
            result.append({
                "name": p.name,
                "summary": data.get("summary", ""),
                "commit": p.stem.split("_")[-1] if "_" in p.stem else "",
            })
        except Exception:
            result.append({"name": p.name, "summary": "", "commit": ""})
    return JSONResponse({"specs": result})


@app.get("/api/specs/{name}")
def read_spec(name: str):
    path = SPECS_DIR / name
    if not path.exists() or not path.is_file():
        raise HTTPException(404, "Spec not found")
    return JSONResponse(json.loads(path.read_text()))


@app.get("/api/sync/output")
def get_sync_output():
    return JSONResponse({"running": _sync_running, "lines": _sync_output_lines[-500:]})


async def _sse_events(generator) -> AsyncGenerator[str, None]:
    async for chunk in generator:
        yield chunk


@app.post("/api/sync")
async def trigger_sync():
    global _sync_running, _sync_output_lines

    if _sync_running:
        return JSONResponse({"started": False, "reason": "Sync already in progress"})

    claude_bin = shutil.which("claude") or str(ROOT / "venv" / "bin" / "claude")
    if not Path(claude_bin).exists() and not shutil.which("claude"):
        return JSONResponse({"started": False, "reason": "claude CLI not found in PATH"})

    _sync_running = True
    _sync_output_lines = []
    _sync_output_lines.append(f"[{_now()}] Sync triggered from dashboard")

    async def run():
        global _sync_running
        try:
            proc = await asyncio.create_subprocess_exec(
                "claude", "-p", "sync",
                "--cwd", str(ROOT),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(ROOT),
            )
            async for raw in proc.stdout:
                line = raw.decode(errors="replace").rstrip()
                _sync_output_lines.append(line)
            await proc.wait()
            _sync_output_lines.append(f"[{_now()}] Process exited with code {proc.returncode}")
        except Exception as e:
            _sync_output_lines.append(f"[{_now()}] ERROR: {e}")
        finally:
            _sync_running = False

    asyncio.create_task(run())
    return JSONResponse({"started": True})


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S UTC")


# ---------------------------------------------------------------------------
# Dashboard HTML (single-file, no build step)
# ---------------------------------------------------------------------------

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Wajo.AI Sync Dashboard</title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --bg: #0f1117; --surface: #1a1d27; --border: #2a2d3e;
    --text: #e2e8f0; --muted: #64748b; --accent: #6366f1;
    --green: #22c55e; --red: #ef4444; --yellow: #f59e0b; --blue: #3b82f6;
  }
  body { background: var(--bg); color: var(--text); font-family: 'SF Mono', 'Fira Code', monospace; font-size: 13px; }
  header { padding: 16px 24px; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 12px; }
  header h1 { font-size: 16px; font-weight: 600; color: var(--text); }
  header span { color: var(--muted); font-size: 12px; }
  .badge { padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; }
  .COMPLETED { background: #14532d; color: var(--green); }
  .WORKING   { background: #1e3a5f; color: var(--blue); }
  .FAILED    { background: #450a0a; color: var(--red); }
  .UNKNOWN   { background: #2a2d3e; color: var(--muted); }
  .grid { display: grid; grid-template-columns: 340px 1fr; gap: 0; height: calc(100vh - 57px); }
  .sidebar { border-right: 1px solid var(--border); overflow-y: auto; display: flex; flex-direction: column; gap: 0; }
  .panel { border-bottom: 1px solid var(--border); padding: 16px; }
  .panel h2 { font-size: 11px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 12px; }
  .stat-row { display: flex; justify-content: space-between; align-items: center; padding: 4px 0; }
  .stat-label { color: var(--muted); }
  .stat-val { color: var(--text); font-weight: 500; }
  .mono { font-family: monospace; font-size: 11px; }
  button.sync-btn {
    width: 100%; padding: 10px; border: none; border-radius: 6px;
    background: var(--accent); color: #fff; font-size: 13px; font-weight: 600;
    cursor: pointer; transition: opacity 0.15s;
  }
  button.sync-btn:disabled { opacity: 0.4; cursor: not-allowed; }
  button.sync-btn:hover:not(:disabled) { opacity: 0.85; }
  .history-item { padding: 8px 0; border-bottom: 1px solid var(--border); cursor: pointer; }
  .history-item:last-child { border-bottom: none; }
  .history-item:hover .hi-commit { color: var(--accent); }
  .hi-commit { font-size: 11px; font-family: monospace; color: var(--muted); }
  .hi-summary { font-size: 12px; color: var(--text); margin: 2px 0; line-height: 1.4; }
  .hi-ts { font-size: 10px; color: var(--muted); }
  .main-area { display: flex; flex-direction: column; overflow: hidden; }
  .tabs { display: flex; border-bottom: 1px solid var(--border); padding: 0 16px; }
  .tab { padding: 10px 14px; font-size: 12px; cursor: pointer; color: var(--muted); border-bottom: 2px solid transparent; }
  .tab.active { color: var(--accent); border-bottom-color: var(--accent); }
  .tab-content { flex: 1; overflow: hidden; display: none; }
  .tab-content.active { display: flex; flex-direction: column; overflow: hidden; }
  .log-area { flex: 1; overflow-y: auto; padding: 12px 16px; background: var(--bg); }
  .log-line { font-size: 11px; line-height: 1.6; white-space: pre-wrap; word-break: break-all; }
  .log-line.err { color: var(--red); }
  .log-line.ok  { color: var(--green); }
  .log-line.info { color: var(--blue); }
  .spec-viewer { flex: 1; overflow-y: auto; padding: 16px; }
  .spec-field { margin-bottom: 16px; }
  .spec-field label { font-size: 10px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; display: block; margin-bottom: 4px; }
  .spec-field p { font-size: 12px; line-height: 1.6; color: var(--text); }
  .spec-field pre { background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 10px; font-size: 11px; white-space: pre-wrap; overflow-x: auto; }
  .file-action { background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 8px 10px; margin-bottom: 6px; }
  .fa-path { font-family: monospace; font-size: 11px; color: var(--accent); }
  .fa-action { font-size: 10px; padding: 1px 6px; border-radius: 3px; margin-left: 8px; font-weight: 600; }
  .fa-action.MODIFY { background: #1e3a5f; color: var(--blue); }
  .fa-action.CREATE { background: #14532d; color: var(--green); }
  .fa-action.DELETE { background: #450a0a; color: var(--red); }
  .fa-desc { font-size: 11px; color: var(--muted); margin-top: 4px; line-height: 1.4; }
  .empty { color: var(--muted); padding: 24px; text-align: center; font-size: 12px; }
  .pulse { animation: pulse 1.5s infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }
  .running-indicator { font-size: 11px; color: var(--blue); display: flex; align-items: center; gap: 6px; padding: 8px 0; }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--blue); }
</style>
</head>
<body>
<header>
  <h1>Wajo.AI Sync Dashboard</h1>
  <span id="headerStatus" class="badge UNKNOWN">—</span>
  <span id="lastSynced" style="margin-left:auto;font-size:11px;color:var(--muted)"></span>
</header>
<div class="grid">
  <div class="sidebar">
    <div class="panel">
      <h2>Sync</h2>
      <div id="runningIndicator" class="running-indicator" style="display:none">
        <div class="dot pulse"></div> Sync in progress…
      </div>
      <button class="sync-btn" id="syncBtn" onclick="triggerSync()">▶ Sync Now</button>
    </div>
    <div class="panel">
      <h2>State</h2>
      <div class="stat-row"><span class="stat-label">Status</span><span class="stat-val" id="stateStatus">—</span></div>
      <div class="stat-row"><span class="stat-label">Last commit</span><span class="stat-val mono" id="lastCommit">—</span></div>
      <div class="stat-row"><span class="stat-label">Synced at</span><span class="stat-val" id="syncedAt" style="font-size:11px">—</span></div>
    </div>
    <div class="panel" style="flex:1;overflow-y:auto">
      <h2>History</h2>
      <div id="historyList"></div>
    </div>
  </div>
  <div class="main-area">
    <div class="tabs">
      <div class="tab active" onclick="switchTab('sync-output')">Sync Output</div>
      <div class="tab" onclick="switchTab('exec-log')">Execution Log</div>
      <div class="tab" onclick="switchTab('spec-view')">Change Spec</div>
    </div>
    <div class="tab-content active" id="tab-sync-output">
      <div class="log-area" id="syncOutputArea">
        <div class="empty">Click "Sync Now" to start — output will stream here.</div>
      </div>
    </div>
    <div class="tab-content" id="tab-exec-log">
      <div class="log-area" id="execLogArea">
        <div class="empty">Loading…</div>
      </div>
    </div>
    <div class="tab-content" id="tab-spec-view">
      <div class="spec-viewer" id="specViewer">
        <div class="empty">Click a history entry to view its change spec.</div>
      </div>
    </div>
  </div>
</div>

<script>
let activeTab = 'sync-output';
let isRunning = false;
let lastSyncOutputLen = 0;

function switchTab(name) {
  document.querySelectorAll('.tab').forEach((t,i) => {
    const names = ['sync-output','exec-log','spec-view'];
    t.classList.toggle('active', names[i] === name);
  });
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  activeTab = name;
}

async function fetchState() {
  try {
    const r = await fetch('/api/state');
    const d = await r.json();
    const status = d.status || 'UNKNOWN';
    document.getElementById('headerStatus').textContent = status;
    document.getElementById('headerStatus').className = 'badge ' + status;
    document.getElementById('stateStatus').textContent = status;
    const lsc = d.last_synced_commit || '—';
    document.getElementById('lastCommit').textContent = lsc.slice(0,8);
    const lsa = d.last_synced_at ? new Date(d.last_synced_at).toLocaleString() : '—';
    document.getElementById('syncedAt').textContent = lsa;
    document.getElementById('lastSynced').textContent = lsa !== '—' ? 'Last sync: ' + lsa : '';
    renderHistory(d.history || []);
  } catch(e) { console.error('state fetch', e); }
}

function renderHistory(history) {
  const el = document.getElementById('historyList');
  if (!history.length) { el.innerHTML = '<div class="empty">No history yet.</div>'; return; }
  el.innerHTML = [...history].reverse().map(h => `
    <div class="history-item" onclick="loadSpec('${h.change_spec_artifact || ''}', '${h.commit_hash || ''}')">
      <div class="hi-commit">${(h.commit_hash||'').slice(0,8)} <span class="badge ${h.status||''}" style="vertical-align:middle">${h.status||''}</span></div>
      <div class="hi-summary">${h.summary || '(no summary)'}</div>
      <div class="hi-ts">${h.timestamp ? new Date(h.timestamp).toLocaleString() : ''}</div>
    </div>
  `).join('');
}

async function loadSpec(artifactPath, commitHash) {
  switchTab('spec-view');
  const el = document.getElementById('specViewer');
  if (!artifactPath) { el.innerHTML = '<div class="empty">No spec artifact for this entry.</div>'; return; }
  const name = artifactPath.split('/').pop();
  try {
    const r = await fetch('/api/specs/' + encodeURIComponent(name));
    if (!r.ok) { el.innerHTML = '<div class="empty">Spec file not found.</div>'; return; }
    const spec = await r.json();
    el.innerHTML = `
      <div class="spec-field"><label>Summary</label><p>${esc(spec.summary||'')}</p></div>
      <div class="spec-field"><label>Intent</label><p>${esc(spec.intent||'')}</p></div>
      <div class="spec-field"><label>Web Diff Summary</label><p>${esc(spec.web_diff_summary||'')}</p></div>
      <div class="spec-field"><label>Mobile Adaptation Plan</label><p>${esc(spec.mobile_adaptation_plan||'')}</p></div>
      <div class="spec-field"><label>File Actions</label>${renderFileActions(spec.file_actions||[])}</div>
      <div class="spec-field"><label>Replit Prompt</label><pre>${esc(spec.replit_prompt||'')}</pre></div>
      ${spec.notes ? `<div class="spec-field"><label>Notes</label><p>${esc(spec.notes)}</p></div>` : ''}
    `;
  } catch(e) { el.innerHTML = '<div class="empty">Error loading spec.</div>'; }
}

function renderFileActions(actions) {
  if (!actions.length) return '<div class="empty" style="padding:8px">None</div>';
  return actions.map(a => `
    <div class="file-action">
      <span class="fa-path">${esc(a.path||'')}</span>
      <span class="fa-action ${a.action||''}">${a.action||''}</span>
      <div class="fa-desc">${esc(a.description||'')}</div>
    </div>
  `).join('');
}

function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

async function fetchExecLog() {
  if (activeTab !== 'exec-log') return;
  try {
    const r = await fetch('/api/logs?lines=300');
    const d = await r.json();
    const el = document.getElementById('execLogArea');
    if (!d.lines.length) { el.innerHTML = '<div class="empty">No log entries yet.</div>'; return; }
    el.innerHTML = d.lines.map(l => `<div class="log-line ${lineClass(l)}">${esc(l)}</div>`).join('');
    el.scrollTop = el.scrollHeight;
  } catch(e) {}
}

async function fetchSyncOutput() {
  try {
    const r = await fetch('/api/sync/output');
    const d = await r.json();
    const wasRunning = isRunning;
    isRunning = d.running;

    document.getElementById('syncBtn').disabled = isRunning;
    document.getElementById('runningIndicator').style.display = isRunning ? 'flex' : 'none';

    if (d.lines.length !== lastSyncOutputLen) {
      lastSyncOutputLen = d.lines.length;
      const el = document.getElementById('syncOutputArea');
      if (!d.lines.length) { el.innerHTML = '<div class="empty">No output yet.</div>'; return; }
      el.innerHTML = d.lines.map(l => `<div class="log-line ${lineClass(l)}">${esc(l)}</div>`).join('');
      el.scrollTop = el.scrollHeight;
    }

    if (wasRunning && !isRunning) {
      fetchState();
    }
  } catch(e) {}
}

function lineClass(line) {
  const l = line.toLowerCase();
  if (l.includes('error') || l.includes('failed') || l.includes('exception')) return 'err';
  if (l.includes('success') || l.includes('completed') || l.includes('synced')) return 'ok';
  if (l.includes('info') || l.includes('stage') || l.includes('calling')) return 'info';
  return '';
}

async function triggerSync() {
  if (isRunning) return;
  lastSyncOutputLen = 0;
  document.getElementById('syncOutputArea').innerHTML = '<div class="empty">Starting…</div>';
  switchTab('sync-output');
  try {
    const r = await fetch('/api/sync', { method: 'POST' });
    const d = await r.json();
    if (!d.started) {
      document.getElementById('syncOutputArea').innerHTML = `<div class="log-line err">Could not start sync: ${esc(d.reason||'unknown')}</div>`;
    }
  } catch(e) {
    document.getElementById('syncOutputArea').innerHTML = `<div class="log-line err">Request failed: ${esc(String(e))}</div>`;
  }
}

// Polling
fetchState();
fetchSyncOutput();
fetchExecLog();
setInterval(fetchState, 10000);
setInterval(fetchSyncOutput, 2000);
setInterval(fetchExecLog, 5000);
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTMLResponse(DASHBOARD_HTML)


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("DASHBOARD_PORT", 8765))
    print(f"Dashboard running at http://localhost:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
