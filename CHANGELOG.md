# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
