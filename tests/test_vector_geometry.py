"""Characterization tests for vector_geometry: read, polygon, fmt, svg path."""

import json

import pytest

from design_editor import vector_geometry as vg


def test_read_vector_builds_corner_and_symmetrical_nodes():
    v = vg.read_vector({'points': '[[0,0,0,0],[10,0,5,0]]'})
    assert v['closed'] is False
    first, second = v['nodes']
    assert first['type'] == 'corner'
    assert first['incoming'] is None and first['outgoing'] is None
    assert second['type'] == 'symmetrical'
    assert second['incoming'] == {'x': 5, 'y': 0}
    assert second['outgoing'] == {'x': 15, 'y': 0}


def test_read_vector_string_twin_takes_precedence_and_defaults():
    obj = {'vector': json.dumps({'nodes': [], 'closed': True}),
           'points': '[[9,9,0,0]]', 'closed': False}
    assert vg.read_vector(obj) == {'nodes': [], 'closed': True}
    assert vg.read_vector({}) == {'nodes': [], 'closed': False}
    assert vg.read_vector({'closed': True})['closed'] is True


def test_is_polygon_accepts_closed_corner_shape():
    v = vg.read_vector({'points': '[[0,0,0,0],[1,0,0,0],[1,1,0,0]]',
                        'closed': True})
    assert vg.is_polygon(v) is True


def test_is_polygon_rejects_open_handled_or_too_small():
    corners = {'closed': True,
               'nodes': [{'x': 0, 'y': 0}, {'x': 1, 'y': 0}, {'x': 1, 'y': 1}]}
    assert vg.is_polygon(dict(corners, closed=False)) is False
    handled = dict(corners, nodes=[
        {'x': 0, 'y': 0, 'incoming': None, 'outgoing': {'x': 1, 'y': 1}},
        {'x': 1, 'y': 0}, {'x': 1, 'y': 1}])
    assert vg.is_polygon(handled) is False
    assert vg.is_polygon({'closed': True,
                          'nodes': [{'x': 0, 'y': 0}, {'x': 1, 'y': 0}]}) is False


def test_fmt_formats_percent_values():
    assert vg.fmt(0.5) == '50.00000'
    assert vg.fmt(0) == '0.00000'


def test_fmt_rejects_non_finite_values():
    with pytest.raises(ValueError, match='Vector coordinates must be finite'):
        vg.fmt(float('nan'))


def test_polygon_css_emits_four_percent_pairs():
    vector = {'closed': True, 'nodes': [{'x': 0, 'y': 0}, {'x': 1, 'y': 0},
                                        {'x': 1, 'y': 1}, {'x': 0, 'y': 1}]}
    css = vg.polygon_css(vector)
    assert css.startswith('polygon(') and css.endswith(')')
    pairs = css[len('polygon('):-1].split(',')
    assert len(pairs) == 4
    for pair in pairs:
        x, y = pair.split()
        assert x.endswith('%') and y.endswith('%')


def test_svg_path_empty_nodes_is_empty_string():
    assert vg.svg_path({'nodes': [], 'closed': False}) == ''


def test_svg_path_closed_corner_square_uses_lines_and_z():
    vector = {'closed': True, 'nodes': [{'x': 0, 'y': 0}, {'x': 1, 'y': 0},
                                        {'x': 1, 'y': 1}, {'x': 0, 'y': 1}]}
    path = vg.svg_path(vector)
    assert path.startswith('M')
    assert ' L' in path
    assert path.endswith('Z')


def test_svg_path_uses_curves_for_handles_and_omits_z_when_open():
    handled = {'closed': False, 'nodes': [
        {'x': 0, 'y': 0, 'incoming': None, 'outgoing': {'x': 0.5, 'y': 0.5}},
        {'x': 1, 'y': 0, 'incoming': None, 'outgoing': None}]}
    assert 'C' in vg.svg_path(handled)
    open_corners = {'closed': False, 'nodes': [{'x': 0, 'y': 0}, {'x': 1, 'y': 0}]}
    assert not vg.svg_path(open_corners).endswith('Z')
