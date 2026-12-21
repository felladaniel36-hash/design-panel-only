"""Characterization tests for design_editor.icon_vectors (Step 11)."""
import pytest

from design_editor import icon_vectors


def test_point_and_node():
    assert icon_vectors.point(complex(24, 48)) == {'x': 1.0, 'y': 2.0}
    assert icon_vectors.node(complex(0, 24)) == {
        'x': 0.0, 'y': 1.0, 'type': 'corner', 'incoming': None, 'outgoing': None}


def test_contours_closed_rect_contract():
    result = icon_vectors.contours('<path d="M0 0h24v24H0z"/>')
    assert len(result) == 1
    contour = result[0]
    assert contour['filled'] is False
    vector = contour['vector']
    assert vector['closed'] is True
    assert len(vector['nodes']) >= 2
    for n in vector['nodes']:
        assert 0.0 <= n['x'] <= 1.0 and 0.0 <= n['y'] <= 1.0
    # first/last connect: the closing segment targets nodes[0] instead of
    # appending a duplicate start, so the rect keeps exactly 4 nodes.
    assert len(vector['nodes']) == 4


def test_contours_fill_flag():
    filled = icon_vectors.contours('<path fill="currentColor" d="M0 0h24v24H0z"/>')
    assert filled[0]['filled'] is True
    plain = icon_vectors.contours('<path d="M0 0h24v24H0z"/>')
    assert plain[0]['filled'] is False


def test_contours_arc_sets_control_points():
    contour = icon_vectors.contours('<path d="M0 12 A12 12 0 0 1 24 12"/>')[0]
    nodes = contour['vector']['nodes']
    assert contour['vector']['closed'] is False
    # the arc expands to cubics: first node carries outgoing, last carries incoming
    assert nodes[0]['outgoing'] is not None
    assert nodes[-1]['incoming'] is not None


def test_contours_hostile_source_raises():
    with pytest.raises(ValueError):
        icon_vectors.contours('<script>alert(1)</script>')


def test_contours_cache_identity():
    source = '<path d="M0 0h24v24H0z"/>'
    assert icon_vectors.contours(source) is icon_vectors.contours(source)
