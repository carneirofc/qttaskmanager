# Qt Task Manager

A fast, modern desktop task manager for Windows, built with **PySide6** and **psutil**.

Live processes and network connections, plus a set of **read-only** system scanners
(threats, disk cleanup, App Data, registry hygiene and broken shortcuts) — all behind a
clean, themeable Fluent-inspired UI.

📖 **Documentation:** <https://carneirofc.github.io/qttaskmanager/> ·
⬇️ **Download:** [Releases](https://github.com/carneirofc/qttaskmanager/releases)

![Processes tab sorted by CPU, with a selected Python server and its open connections listed below](docs/screenshots/01-processes.png)

*Every screenshot shows the real interface running on invented data.*

---

## Features

| Tab | What it does |
| --- | --- |
| **Processes** | Live table — PID, name, CPU %, memory, threads, status, user, local ports with their state, full command line. Filter across every column, sort, multi-select, kill (single or batch), inspect details, open file location. Per-process connections shown in the panel below. |
| **All Connections** | Live view of every inet connection — local/remote address, state, IPv4/IPv6 — with instant filtering. |
| **Threats** | On-demand heuristic scan that scores running processes for signs of attack, data theft, persistence or coin-mining — weighing process metadata, command line, network connections, Authenticode signature and autostart entries into a 0–100 risk score with per-rule findings. Read-only: it flags, never kills. |
| **Disk Cleanup** | Read-only sizes of dozens of well-known cache/temp locations — Windows temp & shader caches, Windows Update & servicing, crash dumps, every Chromium browser plus Firefox, comms apps (Teams/Discord/Slack/…), and developer caches (pip, npm, uv, Gradle, NuGet, Cargo, Go, …) — each with a *safe to clear* / *review first* recommendation. |
| **App Data** | Browse per-application folders under Roaming, Local, LocalLow and ProgramData, plus dot-folders in your profile — with size, age and hints for possibly *orphaned* or *large & stale* ones. Right-click → Open in Explorer. |
| **Registry** | An **Explorer** for the registry locations where Windows records applications (Uninstall, App Paths, Run/RunOnce, Classes), plus an **Issues** scan that flags entries whose target is gone. |
| **Broken Links** | Start Menu / Desktop shortcuts whose target executable no longer exists. |
| **MCP** | Turn on a local [Model Context Protocol](https://modelcontextprotocol.io) server so an AI assistant can read your machine's live metrics, processes, connections and scan results. Binds to `127.0.0.1` only, gated by a bearer token, **off by default**. Copy-paste setup for Claude Code, GitHub Copilot, OpenAI Codex or any generic MCP client. Data tools are read-only; operations (kill / cleanup) require your explicit in-app approval and are currently mocked. |

> **The scanners never modify or delete anything.** They only report what you may want
> to review and clean up yourself. Removal actions are intentionally disabled (read-only by design).
> The MCP server is the same: read-only data, and any operation it requests waits for a human to approve it in the app.

### Also

- **Live refresh** with pause/resume and a configurable interval (Settings).
- **Three themes** — Dark, High Contrast and Lilac — switchable live from **View › Theme**.
- **Persistent preferences** — theme, refresh interval and window geometry are remembered.
- **Tools › Run all scans** kicks off every scanner at once.

## Screenshots

| All Connections | Threats |
| --- | --- |
| ![All Connections tab listing processes with local and remote addresses and TCP state](docs/screenshots/02-connections.png) | ![Threats tab with five flagged processes, their risk scores and findings](docs/screenshots/09-threats.png) |

| Disk Cleanup | App Data |
| --- | --- |
| ![Disk Cleanup tab with cache locations sorted by size and a recommendation for each](docs/screenshots/03-disk-cleanup.png) | ![App Data tab with folder sizes, ages and orphaned or stale hints](docs/screenshots/04-appdata.png) |

| Registry Explorer | Broken Links |
| --- | --- |
| ![Registry Explorer showing the uninstall key of an installed application](docs/screenshots/05-registry.png) | ![Broken Links tab listing shortcuts whose target is missing](docs/screenshots/06-broken-links.png) |

| Lilac theme | High Contrast theme |
| --- | --- |
| ![Processes tab in the Lilac theme](docs/screenshots/07-lilac-theme.png) | ![Disk Cleanup tab in the High Contrast theme](docs/screenshots/08-high-contrast.png) |

To render them again after a UI change, on any platform:

```bash
uv run python scripts/screenshots.py
```

## AI agents & MCP

The **MCP** tab turns the app into a local [Model Context Protocol](https://modelcontextprotocol.io)
server, so an AI coding agent can inspect your machine's live state and scan results
as first-class tools — and, with your explicit approval, request actions.

**Security model — safe by default:**

- **Localhost only.** The server binds to `127.0.0.1` and the host is *not*
  configurable. Nothing is exposed to your network.
- **Bearer token.** Every request must send `Authorization: Bearer <token>`.
  The token is generated once and can be copied or regenerated from the tab.
- **Off by default.** You flip *Enable server* yourself; the choice is remembered.
- **Read-only data, human-approved actions.** Data tools only observe. Any
  mutating operation is gated behind an in-app approval (see below).

### Tools exposed

| Kind | Tools |
| --- | --- |
| **Read-only data** | `get_system_metrics`, `list_processes`, `get_process`, `list_connections` |
| **Read-only scans** | `scan_threats`, `scan_disk_cleanup`, `scan_appdata`, `scan_registry`, `scan_broken_links` |
| **Operation requests** (human-in-the-loop) | `request_kill_process`, `request_disk_cleanup`, `request_registry_cleanup`, `request_link_cleanup` |
| **Polling** | `get_operation_status`, `list_pending_operations` |

### Human-in-the-loop operations

A `request_*` tool **never acts on its own.** It enqueues an approval request,
raises a system-tray notification, and returns `{"status": "pending", "request_id": …}`.
The request appears in the tab's **approvals queue** where you click *Approve* or
*Deny*; the agent learns the outcome by polling `get_operation_status`.

> Operations are currently **mocked** — approving one records what it *would* have
> done (e.g. `MOCK: would have killed PID 1234`) and changes nothing on your system.
> The full human-in-the-loop path is real; only the final effect is a no-op.

### Connect an agent

Enable the server, then copy the ready-made config from the tab (the port and
token are filled in live). The formats below use the default port `8765`; replace
`<TOKEN>` with the value shown in the tab.

**Claude Code**

```bash
claude mcp add --transport http qttaskmanager http://127.0.0.1:8765/mcp \
  --header "Authorization: Bearer <TOKEN>"
```

**GitHub Copilot** (`.vscode/mcp.json` — VS Code uses the `servers` key):

```json
{
  "servers": {
    "qttaskmanager": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp",
      "headers": { "Authorization": "Bearer <TOKEN>" }
    }
  }
}
```

**OpenAI Codex** (`~/.codex/config.toml` — token comes from an env var):

```toml
[mcp_servers.qttaskmanager]
url = "http://127.0.0.1:8765/mcp"
bearer_token_env_var = "QTM_MCP_TOKEN"
```

Then set `QTM_MCP_TOKEN` to the token before launching Codex.

**Any other MCP client** — point it at the Streamable HTTP endpoint
`http://127.0.0.1:8765/mcp` and send the `Authorization: Bearer <TOKEN>` header.
The tab also offers a generic `mcpServers` JSON block.

## Documentation

Full documentation — installation, a guide for every tab, the MCP server, the
architecture and build instructions — lives at
**<https://carneirofc.github.io/qttaskmanager/>**.

The site is a [Docusaurus](https://docusaurus.io/) project under [`website/`](website/);
pushing changes there to `master` republishes it via
[`.github/workflows/docs.yml`](.github/workflows/docs.yml). To preview it locally:

```bash
cd website
npm install
npm start
```

> One-time repo setup for publishing: **Settings → Pages → Source = GitHub Actions**.

## Requirements

- **Windows** (the scanners use the registry, AppData roots, the Recycle Bin and `.lnk` shortcuts).
- **Python ≥ 3.14**
- [`uv`](https://docs.astral.sh/uv/) (recommended) for dependency management.

Dependencies: `pyside6 >= 6.7`, `psutil >= 5.9`, `mcp >= 1.2` (the MCP server;
pulls in `uvicorn`, `anyio` and `httpx`).

## Run

```powershell
uv sync
uv run python main.py
```

Killing system-owned processes and reading some locations requires elevation —
run from an **administrator** terminal for full access.

## Build a standalone executable

A onefile Windows `.exe` is produced with Nuitka via `pyside6-deploy`:

```powershell
.\build.ps1            # output: dist\QtProcMan.exe
.\build.ps1 -Clean     # remove previous build artifacts first
```

The build syncs the `dev` dependency group (which provides Nuitka), regenerates the
app icon and runs `pyside6-deploy` against `pysidedeploy.spec`.

## How it works

```
Main thread        UI, Qt event loop, model updates
  └─ Worker QThread     blocks on the collector future
       └─ Subprocess        psutil runs here (separate GIL)
  └─ QThreadPool        on-demand scanners (threats / disk / appdata / registry / links)
```

- Process and connection collection runs in a **separate subprocess**
  (`ProcessPoolExecutor`), so psutil's work never touches the main-thread GIL and
  the UI stays responsive even under load.
- A worker `QThread` drives that subprocess on a timer and hands results back to the
  GUI via queued signals.
- Each scanner is a cancellable job on the global `QThreadPool`, reporting progress
  and streaming results back to its tab.

## Project layout

```
main.py              entry point — QApplication + MainWindow
build.ps1            standalone-exe build script (pyside6-deploy)
pysidedeploy.spec    Nuitka / deploy configuration
procman/
  window.py          MainWindow — tabs, menus, worker wiring, kill handling
  collector.py       background QThread driving the collection subprocess
  data.py            pure-psutil collection (no Qt — runs in the subprocess)
  proc_tab.py        Processes tab + per-process connection detail
  port_tab.py        All Connections tab
  scan_tab.py        shared base for the read-only scan tabs
  threat_tab.py / disk_tab.py / appdata_tab.py / registry_tab.py / links_tab.py
  registry_explorer.py   read-only application-registry browser
  theme.py + styles/app.qss   themeable QSS (Dark / High Contrast / Lilac)
  settings.py + settings_dialog.py   persisted preferences
  mcp_tab.py         MCP tab — server controls, client setup, approvals queue
  mcp_server.py      FastMCP app, bearer-token middleware, uvicorn manager
  mcp_data.py        pure-psutil read-only views for the MCP tools (no Qt)
  mcp_approvals.py   thread-safe human-in-the-loop approval broker (mocked exec)
  mcp_instructions.py   per-client (Claude Code / Copilot / Codex) setup snippets
scripts/             screenshots rendered from an invented demo machine
tests/               stdlib unittest suite (run: python -m unittest discover -s tests)
```

## License

See the repository for license details.

Author: [carneirofc](https://github.com/carneirofc) ·
Repository: <https://github.com/carneirofc/qttaskmanager>
