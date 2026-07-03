"""Installed-program inventory + orphaned-folder heuristic (READ-ONLY).

Builds a normalized *token set* from the Windows Uninstall registry keys
(DisplayName / Publisher / InstallLocation) so the App Data scan can flag
folders that have no matching installed program as *possibly orphaned*.

The match is deliberately generous — we would rather leave a stale folder
un-flagged than wrongly claim a still-installed app is gone. Nothing here is
ever written; this only reads HKCU/HKLM Uninstall keys via registry_util.
"""
from __future__ import annotations

import os

import winreg

from .registry_util import subkeys, values

# Folders that belong to Windows itself or shared runtimes/vendors — present
# regardless of any single installed app, so they must never read as orphaned.
SYSTEM_FOLDERS = frozenset({
    "microsoft", "windows", "windowspowershell", "powershell", "packages",
    "temp", "tmp", "cache", "comms", "connecteddevicesplatform", "crashdumps",
    "d3dscache", "elevateddiagnostics", "diagnostics", "history", "inputmethod",
    "vault", "nvidia", "intel", "amd", "realtek", "google",
})

# Corporate/suffix noise that carries no identifying signal.
STOPWORDS = frozenset({
    "llc", "inc", "ltd", "corp", "corporation", "company", "gmbh", "the",
    "software", "technologies", "technology", "systems", "group", "limited",
    "co", "app", "apps",
})


def normalize(s: str) -> str:
    """Lower-case and keep only alphanumerics — 'Google LLC' → 'googlellc'."""
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def _words(s: str) -> set[str]:
    """Maximal alphanumeric runs, lower-cased, length ≥ 3, minus stopwords."""
    out: set[str] = set()
    cur: list[str] = []
    for ch in (s or "").lower():
        if ch.isalnum():
            cur.append(ch)
        elif cur:
            out.add("".join(cur))
            cur = []
    if cur:
        out.add("".join(cur))
    return {w for w in out if len(w) >= 3 and w not in STOPWORDS}


def program_tokens(name: str, publisher: str = "", install_location: str = "") -> set[str]:
    """Identifying tokens for one installed program."""
    tokens = _words(name) | _words(publisher)
    if install_location:
        tokens |= _words(os.path.basename(install_location.rstrip("\\/")))
    full = normalize(name)
    if len(full) >= 3:
        tokens.add(full)
    return tokens


def is_orphaned(folder_name: str, tokens: set[str]) -> bool:
    """True only when a folder confidently has no matching installed program.

    Conservative on every axis: a blank/system folder, an empty inventory
    (registry unreadable → 'unknown'), or any generous substring overlap with
    an installed token all mean *not* orphaned.
    """
    norm = normalize(folder_name)
    if not norm or norm in SYSTEM_FOLDERS:
        return False
    if not tokens:
        return False
    for tok in tokens:
        if norm == tok or norm in tok or tok in norm:
            return False
    return True


# ── registry inventory ────────────────────────────────────────────────────────

HKCU = winreg.HKEY_CURRENT_USER
HKLM = winreg.HKEY_LOCAL_MACHINE
_UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"

# (root, view) — HKLM is read in both registry views; HKCU only once.
_SOURCES = [
    (HKCU, 0),
    (HKLM, winreg.KEY_WOW64_64KEY),
    (HKLM, winreg.KEY_WOW64_32KEY),
]


def installed_programs() -> list[dict]:
    """Enumerate installed programs from the Uninstall keys (read-only).

    Returns one dict per entry with name/publisher/install_location. Entries
    with no DisplayName (update rollups, orphan GUIDs) are skipped. Inaccessible
    keys are silently ignored — this must never raise on a hardened box.
    """
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for root, view in _SOURCES:
        for sub in subkeys(root, _UNINSTALL, view):
            vals = {name: data for name, data, _typ in values(root, f"{_UNINSTALL}\\{sub}", view)}
            name = vals.get("DisplayName")
            if not isinstance(name, str) or not name.strip():
                continue
            publisher = vals.get("Publisher") if isinstance(vals.get("Publisher"), str) else ""
            install = vals.get("InstallLocation") if isinstance(vals.get("InstallLocation"), str) else ""
            dedup = (name, publisher)
            if dedup in seen:
                continue
            seen.add(dedup)
            rows.append({
                "name": name,
                "publisher": publisher,
                "install_location": install,
            })
    return rows


def installed_tokens() -> set[str]:
    """Union of program_tokens() over every installed program."""
    tokens: set[str] = set()
    for prog in installed_programs():
        tokens |= program_tokens(prog["name"], prog["publisher"], prog["install_location"])
    return tokens
