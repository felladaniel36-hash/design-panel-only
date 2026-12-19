"""Golden export: the folder tree for each stack is byte-identical across refactors.

Hashes live in ``tests/golden/export_hashes.json``. If an export change is
intentional, regenerate them with ``python tests/golden/regenerate.py`` and
review the diff in the same commit.
"""
import hashlib
import json
from pathlib import Path

import pytest

from design_editor import stack_export

from helpers import design

GOLDEN = json.loads((Path(__file__).parent / 'golden' / 'export_hashes.json').read_text(encoding='utf-8'))


def export_digest(stack, tmp_path):
    d = design(stack=stack)
    d['pages'].append({'id': 'p2', 'name': 'About', 'width': 1440, 'height': 810,
                       'nodes': [dict(d['pages'][0]['nodes'][0], uid='m1')]})
    stack_export.write_folder(tmp_path, 'Demo', d)
    h = hashlib.sha256()
    # Hash POSIX relative paths and sort by parts so Windows (backslashes) and
    # Linux produce the same digest; str(path) would differ by separator.
    files = [p for p in tmp_path.rglob('*') if p.is_file()]
    for p in sorted(files, key=lambda q: q.relative_to(tmp_path).parts):
        h.update(p.relative_to(tmp_path).as_posix().encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


@pytest.mark.parametrize('stack', sorted(GOLDEN))
def test_export_matches_golden(stack, tmp_path):
    assert export_digest(stack, tmp_path) == GOLDEN[stack]
