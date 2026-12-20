import json
import pytest
from design_editor import project_io as p
from design_editor.panel_validation import ProjectIOError
from helpers import FULL_NODE


def _doc(node=None):
    node = node or dict(FULL_NODE, uid='n1')
    return {'schema_version': 2,
            'project': {'name': 'T', 'stack': 'HTML + CSS + JavaScript', 'mode': 'Web app', 'height': 810},
            'pages': [{'id': 'page-1', 'name': 'Page 1', 'height': 810, 'width': 1440, 'nodes': [node]}],
            'assets': [], 'activePageId': 'page-1', 'serial': 1, 'pageSerial': 1}


CASES = {
    'page-width': lambda d: d['pages'][0].__setitem__('width', 'abc'),
    'page-height': lambda d: d['pages'][0].__setitem__('height', 'abc'),
    'points-non-numeric': lambda d: d['pages'][0]['nodes'][0].__setitem__('points', json.dumps([['a', 'b', 'c', 'd']])),
    'serial-infinity': lambda d: d.__setitem__('serial', float('inf')),
    'page-serial-infinity': lambda d: d.__setitem__('pageSerial', float('inf')),
    'serial-nan': lambda d: d.__setitem__('serial', float('nan')),
    'project-height-text': lambda d: d['project'].__setitem__('height', 'abc'),
}


@pytest.mark.parametrize('case', CASES)
def test_corrupt_values_raise_project_io_error(case, tmp_path):
    doc = _doc()
    CASES[case](doc)
    with pytest.raises(ProjectIOError):
        p.save_project(doc, tmp_path / 'x.json')
    assert list(tmp_path.iterdir()) == []      # nothing written, no stray .tmp


def _vec(*anchors):
    return json.dumps({'closed': True, 'nodes': [{'x': x, 'y': y} for x, y in anchors]})


def test_v2_vector_anchor_outside_unit_box_is_not_rescaled():
    node = dict(FULL_NODE, uid='n1', vector=_vec((0.1, 0.1), (1.2, 0.5), (0.5, 0.9)))
    out = p.prepare(_doc(node))
    xs = [n['x'] for n in json.loads(out['pages'][0]['nodes'][0]['vector'])['nodes']]
    assert xs == [0.1, 1.2, 0.5]


def test_out_of_box_anchor_survives_save_load_cycles(tmp_path):
    node = dict(FULL_NODE, uid='n1', vector=_vec((0.1, 0.1), (1.2, 0.5), (0.5, 0.9)))
    path = tmp_path / 'a.json'
    p.save_project(_doc(node), path)
    first, _ = p.load_project(path)
    p.save_project(first, path)
    second, _ = p.load_project(path)
    assert first == second
    assert json.loads(second['pages'][0]['nodes'][0]['vector'])['nodes'][1]['x'] == 1.2


def _v1_doc(node):
    return {'schema_version': 1, 'name': 'T', 'stack': 'HTML + CSS + JavaScript',
            'mode': 'Web app', 'height': 810,
            'pages': [{'id': 'page-1', 'name': 'Page 1', 'height': 810, 'width': 1440, 'nodes': [node]}],
            'assets': [], 'activePageId': 'page-1', 'serial': 1, 'pageSerial': 1}


def test_v1_pixel_vector_anchors_are_normalized_to_unit_box():
    node = {'uid': 'n1', 'kind': 'Shape', 'x': 144, 'y': 81, 'w': 200, 'h': 100,
            'vector': _vec((20, 10), (100, 50), (200, 90))}
    out = p.prepare(_v1_doc(node))
    nodes = json.loads(out['pages'][0]['nodes'][0]['vector'])['nodes']
    assert [point['x'] for point in nodes] == [0.1, 0.5, 1.0]
    assert [point['y'] for point in nodes] == [0.1, 0.5, 0.9]


def test_v1_pixel_vector_non_numeric_handle_raises_project_io_error():
    vector = json.dumps({'closed': True, 'nodes': [
        {'x': 20, 'y': 10, 'outgoing': {'x': 'bad', 'y': 0}},
        {'x': 100, 'y': 50}, {'x': 200, 'y': 90},
    ]})
    node = {'uid': 'n1', 'kind': 'Shape', 'x': 144, 'y': 81, 'w': 200, 'h': 100,
            'vector': vector}
    with pytest.raises(ProjectIOError, match='non-numeric vector handle'):
        p.prepare(_v1_doc(node))
