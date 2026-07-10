"""Disk-cleanup scan — enumerate well-known Windows junk/cache/temp locations
and report their size. READ-ONLY: nothing is ever deleted here.
"""
from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from threading import Event

from .scan_data import human_size, dir_size, SEV_OK, SEV_REVIEW

# (display name, path, default severity, note)
def _locations(environ: Mapping[str, str] | None = None) -> list[tuple[str, str, str, str]]:
    """Build the (name, path, severity, note) table of cleanup candidates.

    ``environ`` is injectable for tests; production reads the live process env.
    """
    env = (os.environ if environ is None else environ).get
    local       = env("LOCALAPPDATA", "")
    locallow    = j_safe(env("USERPROFILE", ""), "AppData", "LocalLow")
    appdata     = env("APPDATA", "")
    userprofile = env("USERPROFILE", "")
    windir      = env("SystemRoot", r"C:\Windows")
    sysdrive    = env("SystemDrive", "C:")
    sysroot     = sysdrive + os.sep                      # 'C:\'
    programdata = env("ProgramData", r"C:\ProgramData")
    pf86        = env("ProgramFiles(x86)", "")
    temp        = env("TEMP", "")

    j = os.path.join
    rows: list[tuple[str, str, str, str]] = []

    # ── Windows temp / system caches ──────────────────────────────────────────
    rows += [
        ("User Temp",               temp,
         SEV_OK,     "Per-user temporary files — generally safe to clear."),
        ("Windows Temp",            j(windir, "Temp"),
         SEV_OK,     "System temporary files — generally safe to clear."),
        ("Prefetch",                j(windir, "Prefetch"),
         SEV_REVIEW, "App-launch optimisation data — rebuilt automatically."),
        ("Font cache",              j(windir, "ServiceProfiles", "LocalService",
                                       "AppData", "Local", "FontCache"),
         SEV_OK,     "Font cache — rebuilt automatically."),
        ("Thumbnail / icon cache",  j(local, "Microsoft", "Windows", "Explorer"),
         SEV_OK,     "thumbcache_*.db / iconcache — rebuilt on demand."),
        ("Explorer caches",         j(local, "Microsoft", "Windows", "Caches"),
         SEV_OK,     "Shell/Explorer state caches — rebuilt on demand."),
        ("Internet cache",          j(local, "Microsoft", "Windows", "INetCache"),
         SEV_OK,     "Cached web content (WinINet)."),
        ("Temporary Internet Files", j(local, "Microsoft", "Windows",
                                        "Temporary Internet Files"),
         SEV_OK,     "Legacy WinINet cache — rebuilt on demand."),
        ("Web cache (WebCacheV*)",  j(local, "Microsoft", "Windows", "WebCache"),
         SEV_REVIEW, "Explorer/Edge history & cookies database."),
        ("Browsing history",        j(local, "Microsoft", "Windows", "History"),
         SEV_REVIEW, "Legacy Explorer/IE browsing history."),
        ("INetCache (LocalLow)",    j(locallow, "Microsoft", "Internet Explorer"),
         SEV_OK,     "Low-integrity browser cache."),
        ("Recent items",            j(appdata, "Microsoft", "Windows", "Recent"),
         SEV_REVIEW, "Recently-opened file shortcuts (jump lists)."),
        ("Notifications database",  j(local, "Microsoft", "Windows", "Notifications"),
         SEV_REVIEW, "Toast-notification history (wpndatabase.db)."),
        ("RDP bitmap cache",        j(local, "Microsoft", "Terminal Server Client", "Cache"),
         SEV_OK,     "Remote-desktop screen cache — rebuilt on connect."),
        ("Cross-device (CDP) cache", j(local, "ConnectedDevicesPlatform"),
         SEV_REVIEW, "Cross-device / clipboard-sync cache."),
        ("PowerShell command cache", j(local, "Microsoft", "Windows", "PowerShell",
                                        "CommandAnalysis"),
         SEV_OK,     "Tab-completion cache — rebuilt on demand."),
        ("DirectX shader cache",    j(local, "D3DSCache"),
         SEV_OK,     "Compiled shader cache — rebuilt by games/apps."),
        ("NVIDIA shader cache",     j(local, "NVIDIA", "DXCache"),
         SEV_OK,     "GPU shader cache — rebuilt automatically."),
        ("NVIDIA GL cache",         j(local, "NVIDIA", "GLCache"),
         SEV_OK,     "OpenGL shader cache — rebuilt automatically."),
        ("AMD shader cache",        j(local, "AMD", "DxCache"),
         SEV_OK,     "GPU shader cache — rebuilt automatically."),
        ("Intel shader cache",      j(local, "Intel", "ShaderCache"),
         SEV_OK,     "GPU shader cache — rebuilt automatically."),
        ("Downloaded Program Files", j(windir, "Downloaded Program Files"),
         SEV_OK,     "Legacy ActiveX/Java applets — safe to clear."),
    ]

    # ── Windows Update / servicing / setup ────────────────────────────────────
    rows += [
        ("Windows Update cache",    j(windir, "SoftwareDistribution", "Download"),
         SEV_REVIEW, "Downloaded update packages; safe once updates are installed."),
        ("Delivery Optimization",   j(windir, "SoftwareDistribution", "DeliveryOptimization"),
         SEV_REVIEW, "Peer-to-peer update cache — rebuilt as needed."),
        ("Windows.old",             j(sysroot, "Windows.old"),
         SEV_REVIEW, "Previous Windows install — needed to roll back an upgrade."),
        ("CBS logs",                j(windir, "Logs", "CBS"),
         SEV_REVIEW, "Component-servicing logs — large after updates."),
        ("DISM logs",               j(windir, "Logs", "DISM"),
         SEV_REVIEW, "Servicing (DISM) logs — safe once servicing is done."),
        ("Setup logs (Panther)",    j(windir, "Panther"),
         SEV_REVIEW, "Windows setup/upgrade logs."),
        ("Setup downloads (~BT)",   j(sysroot, "$WINDOWS.~BT"),
         SEV_REVIEW, "Upgrade staging — left over after a feature update."),
        ("Setup downloads (~WS)",   j(sysroot, "$WINDOWS.~WS"),
         SEV_REVIEW, "Upgrade staging — left over after a feature update."),
        ("Upgrade rollback ($GetCurrent)", j(sysroot, "$GetCurrent"),
         SEV_REVIEW, "Leftover feature-update download/logs."),
        ("Reset staging ($SysReset)", j(sysroot, "$SysReset"),
         SEV_REVIEW, "Leftover 'Reset this PC' staging and logs."),
        ("Update session logs",     j(programdata, "USOShared", "Logs"),
         SEV_REVIEW, "Update Orchestrator (USO) session logs."),
    ]

    # ── Crash dumps / error reporting / diagnostics ───────────────────────────
    rows += [
        ("Crash dumps",             j(local, "CrashDumps"),
         SEV_REVIEW, "Per-user application crash dumps."),
        ("Windows Error Reporting", j(programdata, "Microsoft", "Windows", "WER"),
         SEV_REVIEW, "Error-reporting queue and archive."),
        ("WER (per-user)",          j(local, "Microsoft", "Windows", "WER"),
         SEV_REVIEW, "Per-user error-reporting queue and archive."),
        ("Kernel minidumps",        j(windir, "Minidump"),
         SEV_REVIEW, "Kernel crash minidumps."),
        ("Full memory dump",        j(windir, "MEMORY.DMP"),
         SEV_REVIEW, "Kernel memory dump from the last crash — can be huge."),
        ("Live kernel reports",     j(windir, "LiveKernelReports"),
         SEV_REVIEW, "Live kernel dump reports — safe to clear."),
        ("Performance logs",        j(sysroot, "PerfLogs"),
         SEV_OK,     "Diagnostic performance traces."),
        ("Telemetry (DiagTrack)",   j(programdata, "Microsoft", "Diagnosis"),
         SEV_REVIEW, "Connected-user-experience telemetry staging."),
        ("Hibernation file",        j(sysroot, "hiberfil.sys"),
         SEV_REVIEW, "Reclaim with 'powercfg /h off' — do not delete directly."),
        ("Windows Defender scans",  j(programdata, "Microsoft", "Windows Defender",
                                       "Scans", "History"),
         SEV_REVIEW, "Antivirus scan history — rebuilt over time."),
    ]

    # ── Browsers ──────────────────────────────────────────────────────────────
    # Chromium-family browsers keep several cache trees per profile; clear all.
    chromium = [
        ("Chrome",  j(local, "Google", "Chrome", "User Data")),
        ("Edge",    j(local, "Microsoft", "Edge", "User Data")),
        ("Brave",   j(local, "BraveSoftware", "Brave-Browser", "User Data")),
        ("Vivaldi", j(local, "Vivaldi", "User Data")),
        ("Opera",   j(appdata, "Opera Software", "Opera Stable")),
        ("Opera GX", j(appdata, "Opera Software", "Opera GX Stable")),
    ]
    for label, base in chromium:
        rows += [
            (f"{label} cache",        j(base, "Default", "Cache"),
             SEV_OK, "Browser cache — rebuilt automatically."),
            (f"{label} code cache",   j(base, "Default", "Code Cache"),
             SEV_OK, "Compiled-script cache — rebuilt automatically."),
            (f"{label} GPU cache",    j(base, "Default", "GPUCache"),
             SEV_OK, "GPU shader cache — rebuilt automatically."),
            (f"{label} media cache",  j(base, "Default", "Media Cache"),
             SEV_OK, "Streamed-media cache — rebuilt automatically."),
            (f"{label} service-worker cache", j(base, "Default", "Service Worker",
                                                "CacheStorage"),
             SEV_OK, "Service-worker cache storage — rebuilt on demand."),
            (f"{label} GrShaderCache", j(base, "GrShaderCache"),
             SEV_OK, "Skia GPU shader cache — rebuilt automatically."),
        ]
    rows += [
        ("Firefox profiles",        j(appdata, "Mozilla", "Firefox", "Profiles"),
         SEV_REVIEW, "Includes cache *and* profile data — review before clearing."),
        ("Firefox cache",           j(local, "Mozilla", "Firefox", "Profiles"),
         SEV_OK,     "Firefox on-disk cache — rebuilt automatically."),
    ]

    # ── Communication / media apps ────────────────────────────────────────────
    rows += [
        ("Teams cache",             j(appdata, "Microsoft", "Teams", "Cache"),
         SEV_OK,     "Classic Teams cache — rebuilt automatically."),
        ("Teams (new) cache",       j(local, "Packages",
                                       "MSTeams_8wekyb3d8bbwe", "LocalCache"),
         SEV_REVIEW, "New Teams local cache."),
        ("Discord cache",           j(appdata, "discord", "Cache"),
         SEV_OK,     "Discord cache — rebuilt automatically."),
        ("Slack cache",             j(appdata, "Slack", "Cache"),
         SEV_OK,     "Slack cache — rebuilt automatically."),
        ("Signal cache",            j(appdata, "Signal", "Cache"),
         SEV_OK,     "Signal cache — rebuilt automatically."),
        ("Skype cache",             j(appdata, "Microsoft", "Skype for Desktop", "Cache"),
         SEV_OK,     "Skype cache — rebuilt automatically."),
        ("Spotify cache",           j(local, "Spotify", "Storage"),
         SEV_OK,     "Streamed-audio cache — rebuilt automatically."),
        ("Zoom cache",              j(appdata, "Zoom", "data"),
         SEV_REVIEW, "Zoom local data and cache."),
        ("OneDrive logs",           j(local, "Microsoft", "OneDrive", "logs"),
         SEV_OK,     "OneDrive sync logs — safe to clear."),
        ("Office document cache",   j(local, "Microsoft", "Office", "16.0",
                                       "OfficeFileCache"),
         SEV_REVIEW, "Office upload cache — flush only when fully synced."),
    ]

    # ── Developer tool caches ─────────────────────────────────────────────────
    rows += [
        ("npm cache",               j(local, "npm-cache"),
         SEV_OK,     "Node package cache — re-downloaded on demand."),
        ("npm cache (roaming)",     j(appdata, "npm-cache"),
         SEV_OK,     "Node package cache — re-downloaded on demand."),
        ("Yarn cache",              j(local, "Yarn", "Cache"),
         SEV_OK,     "Yarn package cache — re-downloaded on demand."),
        ("Yarn Berry cache",        j(local, "Yarn", "Berry", "cache"),
         SEV_OK,     "Yarn 2+ global cache — re-downloaded on demand."),
        ("pnpm store",              j(local, "pnpm", "store"),
         SEV_REVIEW, "pnpm content-addressable store — shared across projects."),
        ("pip cache",               j(local, "pip", "Cache"),
         SEV_OK,     "Python wheel cache — re-downloaded on demand."),
        ("uv cache",                j(local, "uv", "cache"),
         SEV_OK,     "uv package cache — re-downloaded on demand."),
        ("Poetry cache",            j(local, "pypoetry", "Cache"),
         SEV_OK,     "Poetry package cache — re-downloaded on demand."),
        ("NuGet packages",          j(userprofile, ".nuget", "packages"),
         SEV_REVIEW, ".NET package cache — re-downloaded on demand."),
        ("NuGet http cache",        j(local, "NuGet", "v3-cache"),
         SEV_OK,     "NuGet HTTP response cache — re-downloaded on demand."),
        ("Gradle cache",            j(userprofile, ".gradle", "caches"),
         SEV_REVIEW, "Gradle build cache — re-downloaded on demand."),
        ("Maven repository",        j(userprofile, ".m2", "repository"),
         SEV_REVIEW, "Maven local repo — re-downloaded on demand."),
        ("Go module cache",         j(userprofile, "go", "pkg", "mod"),
         SEV_REVIEW, "Go module cache — re-downloaded on demand."),
        ("Cargo registry",         j(userprofile, ".cargo", "registry"),
         SEV_REVIEW, "Rust crate cache — re-downloaded on demand."),
        ("Deno cache",              j(local, "deno"),
         SEV_REVIEW, "Deno module & compile cache — re-downloaded on demand."),
        ("Playwright browsers",     j(local, "ms-playwright"),
         SEV_REVIEW, "Downloaded test browsers — re-downloaded on demand."),
        ("Cypress cache",           j(local, "Cypress", "Cache"),
         SEV_OK,     "Cypress binary cache — re-downloaded on demand."),
        ("WinGet download cache",   j(local, "Microsoft", "WinGet", "Cache"),
         SEV_OK,     "WinGet installer download cache — re-downloaded on demand."),
        (".NET generic cache",      j(userprofile, ".cache"),
         SEV_REVIEW, "Generic per-user tool cache (~/.cache)."),
        ("VS Code cache",           j(appdata, "Code", "Cache"),
         SEV_OK,     "Editor cache — rebuilt automatically."),
        ("VS Code CachedData",      j(appdata, "Code", "CachedData"),
         SEV_OK,     "Compiled-extension cache — rebuilt automatically."),
        ("VS Code logs",            j(appdata, "Code", "logs"),
         SEV_OK,     "Editor session logs — safe to clear."),
        ("VS Code cached VSIXs",    j(appdata, "Code", "CachedExtensionVSIXs"),
         SEV_OK,     "Downloaded extension packages — re-downloaded on demand."),
    ]

    # ── Games / launchers ─────────────────────────────────────────────────────
    rows += [
        ("Steam app cache",         j(pf86, "Steam", "appcache"),
         SEV_OK,     "Steam metadata cache — rebuilt automatically."),
        ("Steam downloading",       j(pf86, "Steam", "steamapps", "downloading"),
         SEV_REVIEW, "Partial/paused game downloads."),
        ("Epic web cache",          j(local, "EpicGamesLauncher", "Saved", "webcache"),
         SEV_OK,     "Epic launcher web cache — rebuilt automatically."),
        ("Battle.net cache",        j(appdata, "Battle.net", "Cache"),
         SEV_OK,     "Battle.net launcher cache — rebuilt automatically."),
    ]

    # ── Cloud installers / misc ───────────────────────────────────────────────
    rows += [
        ("Downloads",               j(userprofile, "Downloads"),
         SEV_REVIEW, "Your downloads — REVIEW; never bulk-delete blindly."),
        ("Recycle Bin",             j(sysroot, "$Recycle.Bin"),
         SEV_REVIEW, "Deleted items pending purge. Access may be limited."),
    ]
    return rows


def j_safe(*parts: str) -> str:
    """os.path.join that yields '' if the first part is empty (no anchor)."""
    if not parts or not parts[0]:
        return ""
    return os.path.join(*parts)

_REC = {SEV_OK: "Safe to clear", SEV_REVIEW: "Review first"}


def scan_disk_cleanup(cancel: Event, progress: Callable[[str], None],
                      locations: list[tuple[str, str, str, str]] | None = None) -> list[dict]:
    rows: list[dict] = []
    for name, path, sev, note in (_locations() if locations is None else locations):
        if cancel.is_set():
            break
        # Require an absolute path: a location whose anchor env var was missing
        # collapses to a relative fragment (e.g. 'Microsoft\\Internet Explorer'),
        # which must never be matched against the current directory.
        if not path or not os.path.isabs(path) or not os.path.exists(path):
            continue  # don't clutter the report with locations that aren't present
        progress(f"Scanning: {name}…")

        try:
            if os.path.isfile(path):
                size, files, skipped = os.path.getsize(path), 1, 0
            else:
                size, files, skipped, _newest = dir_size(path, cancel, progress)
        except OSError:
            size, files, skipped = 0, 0, 1

        partial = " (partial — access limited)" if skipped else ""
        rows.append({
            "name":       name,
            "path":       path,
            "size_h":     human_size(size),
            "size_bytes": size,
            "file_count": files,
            "rec":        _REC.get(sev, "Review"),
            "severity":   sev,
            "note":       note + partial,
        })
    return rows
