# Windows launch blocker (resolved, pending checklist sign-off)

## Status

The editor does not close on its own on the reporting machine. The problem
was that the window was taller than the usable desktop, so its title bar and
close button were out of reach. The fix clamps the starting size and position
to the available desktop (`design_editor/window_geometry.py`, used by
`create_window()` in `design_editor/__init__.py`), with tests in
`tests/test_window_geometry.py`.

v1 is **not signed off yet**. Sign-off needs the manual checklist in
`docs/windows-smoke-checklist.md` run on Windows after this change.

## Root cause

On a 1920×1080 display at 150% scaling, the usable desktop is about
1280×680 logical pixels. The editor asked for 1280×800 and was centered on that
area, so its bottom part and title bar fell outside the screen.

## Evidence (timed)

Earlier notes said Qt Quick windows closed right after they appeared. That
conclusion came from output that was printed without timestamps. The timed
runs below show it was wrong.

| Test (Windows, PowerShell) | Timed result |
|---|---|
| `qqw_launch.py` (Qt Quick view inside a QWidget window) | Shown 03:57:28, script quit at 03:57:43 after 15 s. The window stayed open the whole time. |
| `qmltest_launch.py` (empty QML `Window {}`) | Shown 04:00:48, script quit at 04:01:03 after 15 s. Stayed open. |
| `python -m design_editor` | Started 04:01:16. The project UI was shown. The user closed it from the taskbar at about 04:01:59 (exit code 0), because the X button was out of reach. |
| `minimal_window_test.py` (plain QWidget) | Stays open 15 s (earlier result, consistent with the timed tests). |

Earlier runs that reported "closes right after it appears" or "spontaneous
close" were not timed. Where the user closed a window from the taskbar, Windows
reports the close as a system request, which matches the `spontaneous=True`
lines in the early diagnostics. Those results do not show an early close by
the app or by Qt.

The QQuickWidget test also ran with the widget D3D11 backing store disabled
(`QT_WIDGETS_RHI=0`), which still gave a 15-second window. Its effect on Qt 6.12
was not confirmed.

## Checked, no longer relevant

- Admin vs. normal PowerShell (both gave the same timed result in the earlier untimed runs).
- Fresh venv outside the project folder, and a clean boot.
- Intel HD 620 driver 31.0.101.2127: the OpenGL and software renderers gave the same untimed results.

These checks were done before the timed runs, so they should not be cited as
evidence of an early close.

## Remaining steps

1. Run `Install Dependencies.bat` and `Start Design.bat` by double-clicking on
   the reporting machine. Confirm the whole window, including the title bar, is
   on screen.
2. Work through sections 1–6 of `docs/windows-smoke-checklist.md` and paste
   the results table.
3. CI pins Node 20 in `.github/workflows/ci.yml`. The sandbox check ran on Node
   v20.20.2.

## Diagnostic scripts

`scripts/diagnose_launch.py` and `scripts/minimal_window_test.py` stay in the
repo for reference. They are excluded from the release ZIP.
