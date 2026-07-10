# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-07-09
### Added
- Disk Cleanup scan roughly doubles its coverage (~55 → 120 well-known
  locations), all strictly read-only. New candidates span Windows shell/system
  caches (Explorer caches, notification database, RDP bitmap cache, CDP cache,
  Downloaded Program Files), update/setup leftovers (DISM/Panther logs,
  `$WINDOWS.~WS`, `$GetCurrent`, `$SysReset`, USO logs), crash/diagnostics
  (LiveKernelReports, PerfLogs, DiagTrack telemetry, the hibernation file),
  more browser cache trees (media / service-worker / Skia shader), extra apps
  (Signal, Skype, OneDrive logs, Office document cache), developer caches
  (Yarn Berry, Poetry, NuGet HTTP, Deno, Playwright, Cypress, WinGet, VS Code
  logs) and game launchers (Steam, Epic, Battle.net).

### Fixed
- Numeric table columns now sort correctly for values above 2³¹. Qt's default
  `QVariant` comparison mis-ordered byte sizes that straddle the 32-bit
  boundary (pinning small rows in place); the scan proxy now compares sort
  values in Python. Fixes size sorting on the Disk Cleanup tab.

### Changed
- `disk_data` accepts an injectable environment and location list, and the scan
  now ignores non-absolute paths (a location whose anchor variable is missing
  can no longer match the current directory).

## [0.2.0] - 2026-07-03
### Added
- App Data scan now flags **possibly-orphaned** folders — those whose name
  matches no installed program (cross-referenced against the Windows Uninstall
  registry keys). Detection is conservative and remains strictly read-only.
- App Data scan surfaces a **Last modified** age and marks **large & stale**
  folders (over 1 GB and untouched for ~6 months) for review.
- App Data scan now includes profile **dot-folders** (`~/.gradle`, `~/.vscode`,
  …) under a new *Profile* location.
- New `Status` and `Last modified` columns on the App Data tab; the summary line
  reports how many folders look possibly orphaned.

### Changed
- `scan_data.dir_size()` also returns the newest file mtime in a directory tree
  (used for the age/stale signals).
