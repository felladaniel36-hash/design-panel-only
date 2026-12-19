"""Rewrite the golden hash files from the current exporter. Review the diff.

Writes export_hashes.json (per-stack folder digests) and render_hashes.json
(per-page render digests).
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]

from test_export_golden import GOLDEN, export_digest  # noqa: E402
from test_render_golden import render_digests  # noqa: E402

HERE = Path(__file__).parent
stacks = sorted(GOLDEN)
folder = {}
for s in stacks:
    with tempfile.TemporaryDirectory() as t:
        folder[s] = export_digest(s, Path(t))
(HERE / 'export_hashes.json').write_text(json.dumps(folder, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

renders = render_digests()
(HERE / 'render_hashes.json').write_text(json.dumps(renders, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
print('wrote', len(folder), 'stack digests and', len(renders), 'render digests')
