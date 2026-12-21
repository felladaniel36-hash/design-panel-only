"""Step 16 tool purge: legacy-kind migration, registry source asserts, R3 default.

The six tools (Star, Curve, Freehand, Knife, Angled Rectangle, Angled Ellipse)
were removed from the toolbar and render paths. Star and Curve are the only
kinds that ever reached disk, so ``project_io`` remaps them on load; these
tests pin that migration, the clean tool model array, and the templates dock
default.
"""

import json
import math
import re
from pathlib import Path

from design_editor import project_io, vector_geometry, design_ir

REPO = Path(__file__).resolve().parents[1]
PANEL_QML = REPO / 'design_editor' / 'Panel.qml'


def _project(nodes):
    """Minimal valid v2 envelope with the given page nodes (test_project_io pattern)."""
    return {
        'schema_version': 2,
        'project': {'name': 'Legacy', 'stack': 'HTML + CSS + JavaScript',
                    'mode': 'Web app', 'height': 810},
        'pages': [{'id': 'p1', 'name': 'Home', 'width': 1440, 'height': 810,
                   'nodes': nodes}],
        'assets': [],
        'activePageId': 'p1',
        'serial': 1,
        'pageSerial': 1,
    }


def test_legacy_star_remaps_to_polygon_on_load(tmp_path, capsys):
    """A stored kind:"Star" node loads as Polygon with sides preserved and warns."""
    node = {'uid': 'n1', 'kind': 'Star', 'sx': 0.4, 'sy': 0.4,
            'sw': 0.2, 'sh': 0.2, 'sides': 7}
    path = tmp_path / 'legacy-star.json'
    path.write_text(json.dumps(_project([node])), encoding='utf-8')
    doc, warnings = project_io.load_project(path)
    loaded = doc['pages'][0]['nodes'][0]
    assert loaded['kind'] == 'Polygon'
    assert loaded['sides'] == 7
    err = capsys.readouterr().err
    assert "legacy kind 'Star' remapped to 'Polygon'" in err
    assert warnings == []


def test_legacy_curve_remaps_to_path_with_synth_vector(tmp_path, capsys):
    """A stored kind:"Curve" node loads as Path with a sane synthesized vector."""
    node = {'uid': 'n1', 'kind': 'Curve', 'sx': 0.3, 'sy': 0.5,
            'sw': 0.4, 'sh': 0.2, 'curve': 60}
    path = tmp_path / 'legacy-curve.json'
    path.write_text(json.dumps(_project([node])), encoding='utf-8')
    doc, warnings = project_io.load_project(path)
    loaded = doc['pages'][0]['nodes'][0]
    assert loaded['kind'] == 'Path'
    err = capsys.readouterr().err
    assert "legacy kind 'Curve' remapped to 'Path'" in err
    assert warnings == []

    vector = json.loads(loaded['vector'])
    assert vector['closed'] is True
    nodes = vector['nodes']
    assert len(nodes) > 0
    coords = []
    for n in nodes:
        coords.extend((n['x'], n['y']))
        for handle in (n.get('incoming'), n.get('outgoing')):
            if handle:
                coords.extend((handle['x'], handle['y']))
    assert all(math.isfinite(c) for c in coords)
    # Anchors + handles span the normalized local box (the source node box).
    xs = coords[0::2]
    ys = coords[1::2]
    assert min(xs) == 0.0 and max(xs) == 1.0
    assert min(ys) == 0.0 and max(ys) == 1.0

    # The migrated node must parse and render through the surviving paths.
    parsed = vector_geometry.read_vector(loaded)
    assert parsed['closed'] is True and len(parsed['nodes']) == 2
    assert vector_geometry.svg_path(parsed).startswith('M')
    geometry = design_ir.item_geometry(loaded)
    assert geometry['type'] == 'vector' and geometry['closed'] is True


def test_panel_model_array_has_none_of_the_six():
    """The toolbox model array must not offer any removed tool (exact-quoted)."""
    text = PANEL_QML.read_text(encoding='utf-8')
    toolbox = text.index('id: toolbox')
    model_start = text.index('model:[', toolbox)
    model_end = text.index('delegate:ToolFamily', model_start)
    block = text[model_start:model_end]
    for name in ('Star', 'Curve', 'Freehand', 'Knife',
                 'Angled Rectangle', 'Angled Ellipse'):
        assert f'"{name}"' not in block, f'removed tool still in model array: {name}'


def test_templates_open_defaults_false():
    """R3: the templates dock must stay closed on load (fails if reverted)."""
    text = PANEL_QML.read_text(encoding='utf-8')
    match = re.search(r'property bool templatesOpen:\s*(\w+)', text)
    assert match, 'templatesOpen property not found'
    assert match.group(1) == 'false', 'templatesOpen must default to false'
    assert 'objectName:"templatesDock"' in text
