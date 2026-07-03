# MCP Server (local) — Design

**Date:** 2026-07-02
**Status:** Approved (revised 2026-07-03)

## Goal

Add a Model Context Protocol (MCP) server to the Qt Task Manager, exposed over a
**Streamable HTTP** endpoint bound to `127.0.0.1` only, so an MCP client (Claude
Code / Desktop, GitHub Copilot, OpenAI Codex, or any generic MCP client) can
query the machine's live metrics, processes, connections and run the existing
read-only scanners.

The server is **read-only for information**. It may additionally *request*
mutating operations (kill a process, clean up disk/registry/link items), but such
a request **never executes on its own** — a human must explicitly approve it in
the app first, and even then the operation is currently a **mock (no-op)** so the
whole human-in-the-loop path can be built and tested without any destructive
action.

## Decisions (from brainstorming)

- **Security:** bind to `127.0.0.1` **and** require a bearer token. Every client
  must send `Authorization: Bearer <token>`.
- **Default state:** **off**. The user enables it from the MCP tab.
- **Read-only scope:** system metrics, processes + connections (with query params
  and per-PID detail), and the read-only scanners (Threats / Disk / AppData /
  Registry / Broken Links).
- **Operational scope (human-in-the-loop, mocked):** kill process, disk cleanup,
  registry cleanup, link cleanup. Each MCP call only *enqueues an approval
  request* and returns immediately; execution happens only after a human clicks
  **Approve** in the app, and the execution is a no-op that reports what it
  *would* have done.
- **Confirmation UX:** a **system notification** fires and the request lands in a
  **pending-approvals queue** in the MCP tab. Non-blocking — the MCP tool returns
  `pending` and the client polls for the outcome.
- **Port default:** `8765`. Host is hard-pinned to `127.0.0.1`, never configurable.
- **UI placement:** a dedicated **MCP tab** in the main window holds both the live
  controls (enable / port / token / endpoint) **and** the client setup
  instructions **and** the approvals queue. (The controls were originally slated
  for the Settings dialog; they now live in the tab so the feature is
  self-contained.)

## Architecture

Official `mcp` SDK (`FastMCP`) → `streamable_http_app()` ASGI app → wrapped in a
bearer-token ASGI middleware → served by `uvicorn.Server` on a dedicated daemon
thread the app owns. Uvicorn skips signal-handler installation off the main
thread, so this coexists with the Qt event loop without special handling.

The MCP server calls psutil directly on its own thread for read-only data. For a
mutating request it hands an `ApprovalRequest` to a thread-safe `ApprovalBroker`,
which marshals it onto the Qt main thread via a queued signal. It never touches
the Qt collector, the models, or any other main-thread state directly.

```
MCP client ──HTTP──> 127.0.0.1:<port>/mcp
                        └─ TokenAuthMiddleware (401 if no/blank/bad token)
                             └─ FastMCP tool
                                  ├─ read-only: mcp_data / scanner (psutil) ─ JSON back
                                  └─ operation: ApprovalBroker.submit() ─ {pending, id} back
                                        └─(queued signal)→ Qt main thread
                                              ├─ system notification (tray)
                                              └─ Approvals queue in MCP tab
                                                    └─ human Approve/Deny
                                                          └─ mock execution → result
```

## Components

### `procman/mcp_data.py` (pure, no Qt — mirrors `data.py`)

- `system_metrics() -> dict` — CPU total + per-core %, `cpu_count`, freq, load
  avg (where available), virtual/swap memory, per-partition disk usage, disk &
  net IO counters, `boot_time`, uptime seconds, process count.
- `list_processes(name=None, sort_by="cpu", limit=50, min_cpu=0.0, min_mem_mb=0.0)
  -> list[dict]` — filtered/sorted process view. `sort_by` ∈ {cpu, mem, pid,
  name, threads}.
- `process_detail(pid) -> dict` — rich read-only per-process info: name, status,
  exe, cmdline, cwd, username, create_time, cpu times/percent, memory (rss/vms),
  num_threads, parent pid/name, open files, per-process connections. Returns a
  structured `{"error": …}` for a dead/denied PID.
- `list_connections(state=None, pid=None, port=None) -> list[dict]` — inet
  connections with optional filters.

### `procman/mcp_approvals.py` (Qt — the human-in-the-loop bridge)

- `ApprovalRequest` — dataclass: `id` (str), `kind`
  (`kill_process` | `disk_cleanup` | `registry_cleanup` | `link_cleanup`),
  `params` (dict), `summary` (human-readable str), `status`
  (`pending` | `approved` | `denied` | `expired`), `created` (epoch float),
  `result` (str | None).
- `ApprovalBroker(QObject)` — thread-safe bridge between the uvicorn thread and
  the Qt main thread. State guarded by a `QMutex`.
  - `submit(kind, params, summary) -> str` — called on the server thread. Adds a
    `pending` request, emits `request_added(ApprovalRequest)` (queued → main
    thread), returns the new id.
  - `resolve(request_id, approved: bool) -> None` — called from the UI. Flips
    status to `approved`/`denied`; on approve, runs the **mock execution** and
    stores a `result` like `"MOCK: would have killed PID 1234 (nothing was
    actually done)"`. Emits `request_resolved(ApprovalRequest)`.
  - `status(request_id) -> dict` — thread-safe snapshot for client polling.
  - `pending() -> list[ApprovalRequest]` — snapshot of open requests.
  - Requests older than a timeout (default 300 s) are marked `expired` on access.
  - **Mock execution table:** each `kind` maps to a formatter that returns the
    "would have" string. No psutil kill, no file/registry/link deletion — ever.

### `procman/mcp_server.py`

- `build_mcp(settings, broker) -> FastMCP` — `FastMCP("Qt Task Manager",
  stateless_http=True)`; registers:
  - **Read-only:** `get_system_metrics()`, `list_processes(...)`,
    `get_process(pid)`, `list_connections(...)`.
  - **Scanners:** `scan_threats()`, `scan_disk_cleanup()`, `scan_appdata()`,
    `scan_registry()`, `scan_broken_links()` — each runs the existing scanner via
    `anyio.to_thread.run_sync` with a fresh `threading.Event` (never set) and a
    no-op progress callback, so scanners never block the event loop.
  - **Operations (human-in-the-loop, mocked):** `request_kill_process(pid)`,
    `request_disk_cleanup(paths)`, `request_registry_cleanup(keys)`,
    `request_link_cleanup(paths)` — each builds a summary, calls
    `broker.submit(...)`, and returns `{"status": "pending", "request_id": …}`.
  - **Polling:** `get_operation_status(request_id)` and
    `list_pending_operations()` so the client can learn the outcome.
- `TokenAuthMiddleware` — pure ASGI middleware. Reads `Authorization`, requires
  `Bearer <token>`, compares with `hmac.compare_digest`. Anything else → `401`
  JSON. Applied around the streamable-http app.
- `McpServerManager(QObject)` — owns a daemon `threading.Thread` running
  `uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=…,
  log_level="warning"))`. API: `start()`, `stop()` (sets `server.should_exit`,
  joins thread), `restart()`, `is_running() -> bool`, `endpoint_url -> str`
  (`http://127.0.0.1:<port>/mcp`). Emits `state_changed(bool)` for the UI
  indicator. Guards double-start and stop-when-stopped; a bind error (port in
  use) leaves it stopped and surfaces a message.

### `procman/settings.py`

- `mcp_enabled() / set_mcp_enabled(bool)` — default **False**.
- `mcp_port() / set_mcp_port(int)` — default **8765**, validated to 1024–65535.
- `mcp_token()` — returns the stored token, generating one with
  `secrets.token_urlsafe(32)` on first access if absent.
- `regenerate_mcp_token() -> str` — new token, persisted.

### `procman/mcp_tab.py` — the **MCP** tab (`QWidget`)

Added to the main `QTabWidget`. Top-to-bottom:

- **Safety banner** — local-only (127.0.0.1), read-only for data, bearer-token
  protected, operations require in-app approval and are currently mocked.
- **Control row** — `Enable server` checkbox (start/stop uvicorn), `Port` spin box
  (1024–65535), and a live status pill (`● Listening` / `○ Stopped`) driven by
  `McpServerManager.state_changed`.
- **Endpoint** — read-only field `http://127.0.0.1:<port>/mcp` + **Copy**.
- **Token** — masked read-only field + **Copy** and **Regenerate**.
- **Setup instructions** — an inner `QTabWidget`, one sub-tab per client, each a
  read-only code block + **Copy**, with the live port and token interpolated in:
  - **Generic MCP client** — transport (Streamable HTTP), URL, `Authorization:
    Bearer` header, plus a generic `mcpServers` JSON block.
  - **Claude Code** — `claude mcp add --transport http qttaskmanager <url>
    --header "Authorization: Bearer <token>"`.
  - **GitHub Copilot** — `.vscode/mcp.json` with `{ "servers": { … "type":
    "http" … } }`.
  - **OpenAI Codex** — `~/.codex/config.toml` `[mcp_servers.qttaskmanager]` block.

  Exact syntax for each client is verified against current docs at
  implementation time.
- **Approvals** — a table of **pending** requests (kind, summary, age) with
  **Approve** / **Deny** per row, plus a collapsed **history** of resolved
  requests and their mock result. Wired to the broker's `request_added` /
  `request_resolved` signals.

### `procman/window.py`

- Build `ApprovalBroker` and `McpServerManager(self._settings, broker)`.
- Add the MCP tab (after the scan tabs). `start()` on launch if `mcp_enabled()`.
- The tab's Enable checkbox / port changes → `start()` / `stop()` / `restart()`.
- On `request_added`: fire a **system notification** via a minimal
  `QSystemTrayIcon.showMessage(...)`; clicking it raises the window and focuses
  the MCP tab. (A fuller tray/minimize feature is specified separately; this adds
  only the notification-capable icon, which that feature can absorb.)
- `closeEvent`: `stop()` the manager before tearing down the collector thread.
- Subtle status-bar indicator ("MCP ●") shown while listening.

## Error handling

- Missing/blank/wrong token → `401` before reaching any tool.
- Port already in use → manager catches the uvicorn bind error, stays "stopped",
  surfaces a message; app keeps running.
- `get_process` on a dead/denied PID → structured error payload, not a crash.
- Scanner exceptions are caught and returned as an error field.
- Operation request for a bad target → still enqueues; the mock execution reports
  it could not act. An expired request resolves to `expired` and cannot execute.

## Testing (TDD, stdlib `unittest`)

- `mcp_data`: shape/keys of `system_metrics`; `list_processes` filter/sort/limit
  honored; `process_detail` returns own process; not-found path for a bogus PID;
  `list_connections` filters.
- `settings`: enable/port round-trip; token generated once and stable;
  `regenerate` changes it.
- `mcp_approvals`: `submit` returns id + pending status; `resolve(approve)`
  yields a mock result and never mutates anything; `resolve(deny)`; expiry;
  thread-safe submit from a non-Qt thread reaches the queue.
- `TokenAuthMiddleware` / server: drive a live server on an ephemeral port with
  httpx — no header → 401, wrong token → 401, correct token → reaches the MCP
  endpoint.
- `McpServerManager`: `start()` → endpoint reachable → `stop()` → not reachable;
  double-start is a no-op.

## Out of scope (YAGNI)

No OAuth flow, no TLS, no remote/`0.0.0.0` binding, **no real** kill/delete/clear
execution (mock only), no per-tool scopes, no multi-user auth.
