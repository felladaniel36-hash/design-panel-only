#!/usr/bin/env bash
# Launch the Design editor on Linux/macOS. Mirrors "Start Design.bat".
set -euo pipefail
cd "$(dirname "$0")"
if ! python3 -c "import PySide6" >/dev/null 2>&1; then
    echo "Design could not start. If dependencies are missing, run:"
    echo "    python3 -m pip install -r requirements.txt"
    exit 1
fi
exec python3 -m design_editor "$@"
