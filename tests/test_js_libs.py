"""Run the node --test suites for the QML canvas libraries (Step 10)."""
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(shutil.which('node') is None, reason='node not available')
@pytest.mark.parametrize('suite', ['vector.test.js', 'gestures.test.js', 'canvas.test.js'])
def test_js_suite(suite):
    proc = subprocess.run(['node', '--test', f'tests/js/{suite}'], cwd=REPO,
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
