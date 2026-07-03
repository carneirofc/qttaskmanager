# System Tray Icon + Minimize-to-Tray — Design

**Date:** 2026-07-02
**Status:** Approved (design), pending spec review

## Goal

Add a Windows system tray (notification area) icon to Qt Task Manager, and a
user-toggleable **"Minimize to system tray"** setting. When the setting is on,
minimizing the window hides it to the tray instead of the taskbar. The window's
close button (X) continues to quit the app (this is minimize-to-tray, **not**
close-to-tray).

## User decisions

- **Feature:** a real Windows system-tray icon (uses the existing app icon).
- **Minimize behavior:** minimize hides to tray, and this is gated by a setting
  (default **off**).
- **Close (X):** unchanged — quits the app.
- **Balloon tip:** show a one-time notification balloon the first time the app
  hides to the tray, so the user knows where the window went.

## Components

### 1. `procman/tray.py` (new)

A small `SystemTray(QSystemTrayIcon)` wrapper owning the tray icon and its
right-click context menu. Kept in its own module so `window.py` stays focused.

Responsibilities:
- Hold the `QIcon` and tooltip ("Qt Task Manager").
- Build a context menu:
  - **Show / Hide** — emits a signal the window uses to toggle visibility.
  - separator
  - **Exit** — emits a signal the window uses to quit for real.
- Emit a signal on activation (`Trigger` = single click, `DoubleClick`) so the
  window can restore + raise itself.
- Expose `show_message(title, body)` passthrough for the one-time balloon.

Interface (signals):
- `show_hide_requested` — user picked Show/Hide or activated the icon.
- `exit_requested` — user picked Exit.

Depends on: `PySide6.QtWidgets.QSystemTrayIcon/QMenu`, a `QIcon` passed in by
the window.

### 2. `procman/settings.py`

Add a boolean pref mirroring the existing accessors, default **off**, plus a
one-time flag for the balloon so it only ever shows once:

```python
def minimize_to_tray(self) -> bool:
    return self._s.value("minimize_to_tray", False, type=bool)

def set_minimize_to_tray(self, on: bool) -> None:
    self._s.setValue("minimize_to_tray", bool(on))

def tray_hint_shown(self) -> bool:
    return self._s.value("tray_hint_shown", False, type=bool)

def set_tray_hint_shown(self, shown: bool) -> None:
    self._s.setValue("tray_hint_shown", bool(shown))
```

### 3. `procman/settings_dialog.py`

Add a `QCheckBox` **"Minimize to system tray"** to the form, initialized from
`settings.minimize_to_tray()`, plus a `minimize_to_tray() -> bool` accessor that
returns its checked state. Mirrors the existing theme/interval widgets.

### 4. `procman/window.py`

- **`__init__` / `_build_ui`:** create the `SystemTray` (only if
  `QSystemTrayIcon.isSystemTrayAvailable()`), pass it `app_icon()`, connect
  `show_hide_requested` → `_toggle_window_visibility`, `exit_requested` →
  `_exit_from_tray`. Store `self._tray` (may be `None` when unavailable). Read
  `self._minimize_to_tray = self._settings.minimize_to_tray()` into a field.
- **`changeEvent(event)`:** on `QEvent.WindowStateChange`, if the window just
  became minimized **and** `self._minimize_to_tray` **and** `self._tray` exists,
  `QTimer.singleShot(0, self.hide)` (defer the hide so the state change settles)
  and show the one-time balloon if `not settings.tray_hint_shown()` (then set the
  flag). Call `super().changeEvent(event)`.
- **`_toggle_window_visibility`:** if hidden or minimized → `showNormal()`,
  `raise_()`, `activateWindow()`; else `hide()`.
- **`_exit_from_tray`:** set a `self._really_quit = True` guard and call
  `self.close()` (so `closeEvent` runs the existing clean shutdown).
- **`_open_settings`:** after the dialog is accepted, read
  `dlg.minimize_to_tray()`; if changed, persist via
  `settings.set_minimize_to_tray(...)` and update `self._minimize_to_tray`.
- **`closeEvent`:** unchanged shutdown logic, plus `self._tray.hide()` (remove the
  icon) before `super().closeEvent(event)` so the icon doesn't linger.

## Data flow

```
minimize button ─► changeEvent ─► (setting on?) ─► hide() + one-time balloon
tray icon click ─► show_hide_requested ─► showNormal/raise/activate
tray "Exit"     ─► exit_requested ─► close() ─► existing clean shutdown
Settings dialog ─► minimize_to_tray() ─► AppSettings.set_minimize_to_tray + field
```

## Error handling / edge cases

- **No system tray available:** `SystemTray` is not created (`self._tray = None`);
  `changeEvent` skips the hide, so minimize behaves normally. No crash.
- **Balloon shown once:** guarded by `tray_hint_shown` in QSettings.
- **Real exit path:** Exit-from-tray and the window X both go through the existing
  `closeEvent`, which already stops scans, the worker thread and the subprocess
  pool — no duplicate shutdown logic.
- **Deferred hide:** hiding inside `changeEvent` mid-transition can be flaky on
  some platforms; defer with `QTimer.singleShot(0, ...)`.

## Testing

- Manual: toggle the setting on, minimize → window leaves taskbar, icon in tray,
  balloon appears once; click icon → window restores; Exit → app quits cleanly.
- Manual: setting off → minimize behaves normally (taskbar), tray icon still
  present and functional.
- Manual: X always quits.

## Out of scope (YAGNI)

- Close-to-tray (X hiding to tray) — explicitly not wanted.
- Tray menu entries for scans/pause — keep the menu minimal (Show/Hide, Exit).
- Start-minimized / start-with-Windows options.

## Files touched

- `procman/tray.py` (new)
- `procman/settings.py`
- `procman/settings_dialog.py`
- `procman/window.py`
- `README.md` (document the new setting under "Also")
