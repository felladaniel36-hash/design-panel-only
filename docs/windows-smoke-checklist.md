# Windows desktop smoke checklist (manual)

Automated checks cover the offscreen Qt path, the export goldens and the
`node --check` gate. They do **not** cover a real desktop window, fonts loaded
from the network, or the `.bat` launchers. Run this once on Windows before a
release and record the result in the table at the bottom.

Prerequisites: Windows 10/11, Python 3.10+ on PATH, Node 20+ on PATH (for the
exported code checks), internet access (Google Fonts and icons).

## 1. Install and launch
1. Extract the whole ZIP to a new folder (do not move files out of `design_editor`).
2. Double-click `Install Dependencies.bat`. Expect "Dependencies installed." and no errors.
3. Double-click `Start Design.bat`. Expect the editor window to open centered at 1280 x 800 with the "Create a project" dialog.
4. Pass criteria: no console traceback; the window title and menu bar render; fonts look like Inter (not a fallback) in the dialog.

## 2. Setup dialog (approval gate)
1. Leave the name empty: "Create project" stays disabled.
2. Enter a name, select only `HTML`: a "Missing" chip for styling and runtime logic appears; Create stays disabled.
3. Click "Fill missing defaults": the chips clear, the tier badge reads "Full export", Create enables.
4. Tick "Static / No-JS": the tier changes to "Baseline export" and a warning banner explains why.

## 3. Canvas and project round-trip
1. Create a project, draw a rectangle and a text box, drag one, undo (Ctrl+Z) and redo (Ctrl+Y or Ctrl+Shift+Z).
2. File > Save project…, choose a folder, save as `smoke.json`. Expect a status message, no error.
3. Close the window, then run `Start Design.bat` again and use File > Open project…, choosing `smoke.json`. Expect the same objects in the same places and no warnings in the status line.

## 4. Live preview
1. Select a text object and change its font size. The live summary text updates within about half a second.
2. Switch pages (if more than one). The summary follows the active page.

## 5. Exports
1. File > Export source code in project stack… choose an empty folder. Expect "Source code exported · N files".
2. Open `index.html` (or `pages/<slug>/index.html`) in Edge. Fonts load, the layout matches the canvas, and clicks on linked elements navigate.
3. File > Export developer handoff…: expect "Developer handoff exported", and the HTML opens.
4. Run `node --check` on one emitted `.js` file (for example `pages\home\scripts.js`). Expect no output and exit code 0.

## 6. Dialogs
Open each dialog from the menus and close it: Page height, Rotation, New page, Rename page, Save, Open, Export handoff, Export source. None should show an error.

## Results

| Date | Windows version | Python | Node | Steps passed | Notes / failures |
|------|-----------------|--------|------|--------------|------------------|
|      |                 |        |      |              |                  |
