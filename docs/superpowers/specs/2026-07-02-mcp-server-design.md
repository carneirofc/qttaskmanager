# MCP Server (local, read-only) — Design

**Date:** 2026-07-02
**Status:** Approved

## Goal

Add a Model Context Protocol (MCP) server to the Qt Task Manager, exposed over a
**Streamable HTTP** endpoint bound to `127.0.0.1` only, so an MCP client (Claude
Desktop/Code, etc.) can query the machine's live metrics, processes, connections
and run the existing read-only scanners. The server performs **no destructive
actions** — it exposes information and supports investigation, nothing more.

## Decisions (from brainstorming)

- **Security:** bind to `127.0.0.1` **and** require a bearer token. Any client
  must send `Authorization: Bearer <token>`.
- **Default state:** **off**. The user enables it in Settings.
- **Scope:** system metrics, processes + connections (with query params and
  per-PID detail), and the read-only scanners (Threats / Disk / AppData /
  Registry / Broken Links).
- **Port default:** `8765`. Host is hard-pinned to `127.0.0.1`, never configurable.

## Architecture

Official `mcp` SDK (`FastMCP`) → `streamable_http_app()` ASGI app → wrapped in a
bearer-token ASGI middleware → served by `uvicorn.Server` on a dedicated daemon
thread the app owns. Uvicorn skips signal-handler installation off the main
thread, so this coexists with the Qt event loop without special handling.

The MCP server calls psutil directly on its own thread. It does **not** touch the
Qt collector, the models, or any main-thread state — so there is no cross-thread
UI coupling.

```
MCP client ──HTTP──> 127.0.0.1:<port>/mcp
                        └─ TokenAuthMiddleware (401 if no/blank/bad token)
                             └─ FastMCP tool
                                  └─ mcp_data / scanner (psutil, read-only)
                                       └─ JSON result streamed back
```

## Components

### `procman/mcp_data.py` (pure, no Qt — mirrors `data.py`)

- `system_metrics() -> dict` — CPU total + per-core %, `cpu_count`, freq, load
  avg (where available), virtual/swap memory, per-partition disk usage, disk &
  net IO counters, `boot_time`, uptime seconds, process count.
- `list_processes(name=None, sort_by="cpu", limit=50, min_cpu=0.0, min_mem_mb=0.0)
  -> list[dict]` — filtered/sorted process view (same row shape family as
  `data.collect_all`). `sort_by` ∈ {cpu, mem, pid, name, threads}.
- `process_detail(pid) -> dict` — rich read-only per-process info: name, status,
  exe, cmdline, cwd, username, create_time, cpu times/percent, memory (rss/vms),
  num_threads, parent pid/name, open files, per-process connections. Raises a
  clean "not found" for a dead/denied PID.
- `list_connections(state=None, pid=None, port=None) -> list[dict]` — inet
  connections with optional filters.

### `procman/mcp_server.py`

- `build_mcp(settings) -> FastMCP` — `FastMCP("Qt Task Manager",
  stateless_http=True)`; registers read-only tools:
  - `get_system_metrics()`
  - `list_processes(name?, sort_by?, limit?, min_cpu?, min_mem_mb?)`
  - `get_process(pid)`
  - `list_connections(state?, pid?, port?)`
  - `scan_threats()`, `scan_disk_cleanup()`, `scan_appdata()`,
    `scan_registry()`, `scan_broken_links()` — each runs the existing scanner
    via `anyio.to_thread.run_sync` with a fresh `threading.Event` (never set)
    and a no-op progress callback, so scanners never block the event loop.
  - **No kill / delete / clear tools.** Read-only by design.
- `TokenAuthMiddleware` — pure ASGI middleware. Reads `Authorization` header,
  requires `Bearer <token>`, compares with `hmac.compare_digest`. Anything else
  → `401` JSON. Applied around the streamable-http app.
- `McpServerManager(QObject)` — owns a daemon `threading.Thread` running
  `uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=…, log_level="warning"))`.
  API: `start()`, `stop()` (sets `server.should_exit`, joins thread),
  `restart()`, `is_running() -> bool`, `endpoint_url -> str`
  (`http://127.0.0.1:<port>/mcp`). Emits a Qt signal on state change for the UI
  indicator. Guards double-start and stop-when-stopped.

### `procman/settings.py`

- `mcp_enabled() / set_mcp_enabled(bool)` — default **False**.
- `mcp_port() / set_mcp_port(int)` — default **8765**, validated to 1024–65535.
- `mcp_token()` — returns the stored token, generating one with
  `secrets.token_urlsafe(32)` on first access if absent.
- `regenerate_mcp_token() -> str` — new token, persisted.

### `procman/settings_dialog.py`

New "MCP Server (local)" group box:
- **Enable** checkbox.
- **Port** spin box (1024–65535).
- **Token** read-only field + **Copy** and **Regenerate** buttons.
- **Endpoint** label showing `http://127.0.0.1:<port>/mcp`.
- Short hint noting it is localhost-only and read-only.

`SettingsDialog` exposes `mcp_enabled()`, `mcp_port()` for the window to apply.

### `procman/window.py`

- Build `McpServerManager(self._settings)`; call `start()` on launch if
  `mcp_enabled()`.
- On settings save: apply enable/port changes → `start()` / `stop()` /
  `restart()` to match.
- `closeEvent`: `stop()` the manager before tearing down the collector thread.
- Optional subtle status-bar indicator ("MCP ●") shown while listening.

## Data flow

MCP client → `127.0.0.1:<port>/mcp` → token middleware → FastMCP tool →
`mcp_data`/scanner (psutil, read-only) → JSON streamed back. No writes anywhere.

## Error handling

- Missing/blank/wrong token → `401` before reaching any tool.
- Port already in use → manager catches the uvicorn bind error, stays "stopped",
  surfaces a message; app keeps running.
- `get_process` on a dead/denied PID → structured error payload, not a crash.
- Scanner exceptions are caught and returned as an error field.

## Testing (TDD)

- `mcp_data`: shape/keys of `system_metrics`; `list_processes` filter/sort/limit
  honored; `process_detail` returns own process; not-found path for a bogus PID;
  `list_connections` filters.
- `TokenAuthMiddleware`: drive a live server on an ephemeral port with httpx —
  no header → 401, wrong token → 401, correct token → reaches the MCP endpoint.
- `settings`: enable/port round-trip; token generated once and stable;
  `regenerate` changes it.
- `McpServerManager`: `start()` → endpoint reachable → `stop()` → not reachable;
  double-start is a no-op.

## Out of scope (YAGNI)

No OAuth flow, no TLS, no remote/`0.0.0.0` binding, no write/kill/clear tools,
no per-tool scopes, no multi-user auth.
