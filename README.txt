DESIGN EDITOR — STANDALONE

A Python + Qt (PySide6/QML) canvas editor. It designs web and mobile screens
and exports them as interactive prototypes or as source code in the tech
stack you choose.

WINDOWS
1. Extract the entire ZIP to a new folder. Keep the design_editor folder
   intact.
2. Open the folder and double-click "Start Design.bat".
3. If Python dependencies are missing, run "Install Dependencies.bat" first,
   then run "Start Design.bat" again.

LINUX AND MACOS
1. Python 3.10+ and a graphical desktop are required.
2. Install dependencies once:
       python3 -m pip install -r requirements.txt
3. Launch:
       chmod +x start.sh      (first time only)
       ./start.sh
   or directly:
       python3 -m design_editor path/to/project.json

COMMAND LINE
Python 3.10+ and a graphical desktop are required.
    python -m design_editor                     (new project)
    python -m design_editor path/to/project.json  (open a project)

CHOOSING A STACK
The setup dialog resolves your selection. Create project stays disabled until you
give the project a name and the selection is approved:
- Full export: every role is present (structure, style, runtime) and every
  token is mapped.
- Baseline export: a role is missing, or Static / No-JS is on, or a token is
  not mapped. A warning explains which.
- Handoff only: no code files are written. Use the developer handoff report.
- "Fill missing defaults" adds the missing roles so the selection is approved.
- Mobile (390 px) is a responsive web export. Native mobile export is coming
  soon.

EXPORT
"Export source code in project stack…" (File menu) writes a folder: see docs/adr/0003-export-layout-and-manifest.md.
Its README.md lists the tier, mode and any warnings. design-manifest.json
describes the design for developers and AI agents.

NOTES
Google fonts and uncached icons require an internet connection; a failed font
apply appears in the status line, an unavailable symbol says so on its tile,
and cached assets keep working.
Architecture decisions are in docs/adr/. Run the tests with:
    QT_QPA_PLATFORM=offscreen python -m pytest tests/
