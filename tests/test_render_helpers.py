"""Characterization tests for render_helpers: transforms, ids, curved text."""

from design_editor import render_helpers as rh


def test_visual_transform_plain_node_exact_string():
    obj = {'sx': 0, 'sy': 0, 'sw': 0.5, 'sh': 0.2}
    out = rh.visual_transform(obj, 1440, 810)
    # Floats format as 0.0deg — asserted exactly as the source emits them.
    assert out == ('translate(0.00000000%,0.00000000%) scale(1,1) '
                   'skew(0.0deg,0.0deg) rotate(0.0deg)')


def test_visual_transform_flip_angle_and_skew():
    out = rh.visual_transform({'sw': 0.5, 'sh': 0.2, 'flipX': True,
                               'angle': 45, 'skew': 15}, 1440, 810)
    assert 'scale(-1,1)' in out
    assert 'rotate(45.0deg)' in out
    assert 'skew(15.0deg,0.0deg)' in out


def test_visual_transform_zero_width_does_not_divide_by_zero():
    out = rh.visual_transform({'sw': 0, 'sh': 0.2}, 1440, 810)
    assert out.startswith('translate(0.00000000%')


def test_content_id_unknown_or_empty_uid_is_empty():
    assert rh._content_id_attr('missing', {}, '') == ''
    assert rh._content_id_attr('', {'': {'hash': 'h'}}, '') == ''


def test_content_id_hash_only_record_and_escaping():
    out = rh._content_id_attr('u1', {'u1': {'hash': '<evil>'}}, '')
    assert ' data-section-hash="' in out
    assert '<evil>' not in out
    assert '&lt;evil&gt;' in out


def test_content_id_dom_id_is_unique_per_seen_ids():
    id_map = {'u1': {'hash': 'h', 'id': 'sec-x'}}
    seen = {}
    first = rh._content_id_attr('u1', id_map, '', seen)
    second = rh._content_id_attr('u1', id_map, '', seen)
    assert ' id="sec-x"' in first
    assert 'sec-x-2' not in first
    assert ' id="sec-x-2"' in second


def test_content_id_omits_dom_id_when_attrs_already_have_one():
    id_map = {'u1': {'hash': 'h', 'id': 'sec-x'}}
    out = rh._content_id_attr('u1', id_map, ' id="main-content"', {})
    assert 'id="sec-x"' not in out
    assert ' data-section-hash="h"' in out


def test_curved_text_falls_back_and_escapes_hostile_content():
    obj = {'sw': 0.5, 'sh': 0.1, 'caption': '<script>x</script>', 'tint': 'red'}
    out = rh.curved_text_svg(obj, 1440, 810, 'pv')
    assert 'fill:#000000' in out              # hostile tint falls back
    assert '&lt;script&gt;' in out
    assert '<script>' not in out
    assert 'href="#pv-0"' in out


def test_curved_text_multiline_emits_one_path_def_per_line():
    obj = {'sw': 0.5, 'sh': 0.1, 'caption': 'a\nb'}
    out = rh.curved_text_svg(obj, 1440, 810, 'pv')
    assert '<path id="pv-0"' in out
    assert '<path id="pv-1"' in out
