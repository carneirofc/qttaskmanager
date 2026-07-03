"""App Data viewer — enumerate per-application data folders under the standard
Windows AppData roots so they can be browsed and opened. READ-ONLY: this only
reports sizes, ages and locations; navigation/inspection happens via Explorer.

Beyond raw sizes it adds two heuristic, still read-only signals:
  * **Orphaned?** — a folder whose name matches no installed program (see
    installed_data). Conservative: only the AppData/ProgramData vendor folders
    are checked, and only when the installed-program inventory is available.
  * **Large & stale** — a big folder untouched for a long time.
Neither ever deletes anything; they only steer the eye to review candidates.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from threading import Event

from .scan_data import human_size, dir_size, SEV_INFO, SEV_REVIEW
from .installed_data import installed_tokens, is_orphaned

# A folder this big that has not been touched in this long is worth a look.
LARGE_BYTES = 1024 ** 3          # 1 GB
STALE_SECONDS = 180 * 86_400     # ~6 months


def _roots() -> list[tuple[str, str, str]]:
    """(label, path, mode) — 'children' enumerates every sub-folder as an app;
    'dotfolders' enumerates only dot-prefixed dirs (dev/CLI tool data)."""
    env = os.environ.get
    userprofile = env("USERPROFILE", "")
    return [
        ("Roaming",     env("APPDATA", ""), "children"),
        ("Local",       env("LOCALAPPDATA", ""), "children"),
        ("LocalLow",    os.path.join(userprofile, "AppData", "LocalLow") if userprofile else "", "children"),
        ("ProgramData", env("ProgramData", r"C:\ProgramData"), "children"),
        ("Profile",     userprofile, "dotfolders"),
    ]


def _is_app_dir(entry, mode: str) -> bool:
    try:
        if not entry.is_dir(follow_symlinks=False) or entry.is_junction():
            return False
    except OSError:
        return False
    if mode == "dotfolders":
        return entry.name.startswith(".")
    return True


def age_text(mtime: float, now: float) -> str:
    """Human 'last modified' string; '—' when the age is unknown (mtime 0)."""
    if not mtime:
        return "—"
    days = int((now - mtime) // 86_400)
    if days < 1:
        return "today"
    if days < 30:
        unit, n = "day", days
    elif days < 365:
        unit, n = "month", days // 30
    else:
        unit, n = "year", days // 365
    return f"{n} {unit}{'s' if n != 1 else ''} ago"


def classify(orphaned: bool, size_bytes: int, mtime: float, now: float) -> tuple[str, str]:
    """(severity, status) for a folder given its heuristics."""
    if orphaned:
        return SEV_REVIEW, "Orphaned?"
    if size_bytes >= LARGE_BYTES and mtime and (now - mtime) >= STALE_SECONDS:
        return SEV_REVIEW, "Large & stale"
    return SEV_INFO, "OK"


def scan_appdata(cancel: Event, progress: Callable[[str], None],
                 roots: list[tuple[str, str, str]] | None = None,
                 tokens: set[str] | None = None,
                 now: float | None = None) -> list[dict]:
    """Enumerate app-data folders with size/age and orphan/stale flags.

    roots/tokens/now are injectable for tests; production uses the real AppData
    roots, the live installed-program inventory and the current time.
    """
    if roots is None:
        roots = _roots()
    if tokens is None:
        tokens = installed_tokens()
    if now is None:
        now = time.time()

    rows: list[dict] = []
    for label, root, mode in roots:
        if cancel.is_set():
            break
        if not root or not os.path.isdir(root):
            continue
        try:
            with os.scandir(root) as it:
                apps = [e for e in it if _is_app_dir(e, mode)]
        except OSError:
            continue

        for entry in apps:
            if cancel.is_set():
                break
            progress(f"{label}: {entry.name}…")
            size, files, _skipped, mtime = dir_size(entry.path, cancel, progress)
            # Orphan detection only for real vendor folders, not dot-tool caches
            # (those are seldom registered in the Uninstall keys).
            orphaned = is_orphaned(entry.name, tokens) if mode == "children" else False
            severity, status = classify(orphaned, size, mtime, now)
            rows.append({
                "app":        entry.name,
                "root":       label,
                "path":       entry.path,
                "size_h":     human_size(size),
                "size_bytes": size,
                "items":      files,
                "mtime":      mtime,
                "age_h":      age_text(mtime, now),
                "status":     status,
                "severity":   severity,
            })
    return rows
