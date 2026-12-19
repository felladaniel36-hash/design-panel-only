"""Golden render: every fixture page renders byte-identically across refactors.

Covers the 110 catalog template pages (desktop and phone widths) and the
hand-authored coverage pages (icons, shapes, vectors, sections, groups,
behaviour, events) in canvas and flow placement, for both navigation modes.
Hashes live in ``tests/golden/render_hashes.json``. Regenerate only for
intentional output changes with ``python tests/golden/regenerate.py``.
"""
import hashlib
import json
from pathlib import Path

import pytest

from design_editor import export_design

FIXTURES = Path(__file__).parent / 'fixtures'
GOLDEN_FILE = Path(__file__).parent / 'golden' / 'render_hashes.json'
NAVIGATIONS = ('files', 'router')


def _digest(html):
    return hashlib.sha256(html.encode('utf-8')).hexdigest()[:16]


def render_cases():
    """Yield (key, html) for every golden render case."""
    templates = json.loads((FIXTURES / 'templates_fixture.json').read_text(encoding='utf-8'))
    for entry in templates:
        page = {'id': entry['id'], 'name': entry['label'], 'width': entry['width'],
                'height': entry['height'], 'nodes': entry['nodes']}
        for nav in NAVIGATIONS:
            design = {'mobile': entry['width'] < 600, 'height': entry['height'],
                      'stack': 'HTML + CSS + JavaScript', 'placement': 'canvas',
                      'items': page['nodes'], 'assets': [], 'pages': [page]}
            key = f"template:{entry['id']}@{entry['width']}|{nav}"
            yield key, export_design.page_document('Golden', design, page, navigation=nav)
    pages = json.loads((FIXTURES / 'coverage_fixture.json').read_text(encoding='utf-8'))
    for page in pages:
        for placement in ('canvas', 'flow'):
            for nav in NAVIGATIONS:
                design = {'mobile': page['width'] < 600, 'height': page['height'],
                          'stack': 'HTML + CSS + JavaScript', 'placement': placement,
                          'items': page['nodes'], 'assets': [], 'pages': pages}
                key = f"coverage:{page['id']}|{placement}|{nav}"
                yield key, export_design.page_document('Golden', design, page, navigation=nav)


def render_digests():
    return {key: _digest(html) for key, html in render_cases()}


def test_render_golden_matches():
    golden = json.loads(GOLDEN_FILE.read_text(encoding='utf-8'))
    actual = render_digests()
    assert set(actual) == set(golden), 'golden case set changed; regenerate deliberately'
    changed = sorted(k for k in golden if actual[k] != golden[k])
    assert not changed, f'{len(changed)} page(s) changed, first: {changed[:5]}'
