"""Cross-platform launcher contract (Step 8)."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_start_sh_is_present_executable_and_wired():
    path = REPO_ROOT / 'start.sh'
    assert path.exists()
    assert os.access(path, os.X_OK), 'start.sh must be executable'
    text = path.read_text(encoding='utf-8')
    assert 'python3 -m design_editor' in text
    assert 'pip install -r requirements.txt' in text
    assert '"$@"' in text


@pytest.mark.skipif(shutil.which('bash') is None, reason='bash not available')
def test_start_sh_bash_syntax():
    subprocess.run(['bash', '-n', str(REPO_ROOT / 'start.sh')], check=True, timeout=30)


def test_cli_help_exits_zero_without_a_window():
    proc = subprocess.run([sys.executable, '-m', 'design_editor', '--help'],
                          capture_output=True, text=True, timeout=90)
    assert proc.returncode == 0, proc.stderr
    assert 'Design panel' in proc.stdout
