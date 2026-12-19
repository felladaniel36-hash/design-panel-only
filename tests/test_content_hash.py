"""Deterministic content-addressed ids and hashes."""

import pytest

from design_editor import content_hash
from design_editor import design_ir
from design_editor import stack_registry as sr

from helpers import FULL_NODE, design


def _node(uid, **over):
    return dict(FULL_NODE, uid=uid, **over)


def test_same_content_same_hash():
    a = content_hash.content_hash(_node('a', sx=0.1, sy=0.2, sw=0.3, sh=0.4))
    b = content_hash.content_hash(_node('b', sx=0.1, sy=0.2, sw=0.3, sh=0.4))
    assert a == b
    assert content_hash.section_id(a) == content_hash.section_id(b)


def test_geometry_change_changes_hash():
    base = content_hash.content_hash(_node('a'))
    moved = content_hash.content_hash(_node('a', sx=0.5))
    assert base != moved


def test_ephemera_does_not_change_hash():
    """Rename, reselect, rewire, lock or relabel — the hash must not move."""
    base = content_hash.content_hash(_node('a', label='Heading'))
    for over in ({'uid': 'z9'}, {'label': 'Renamed'}, {'locked': True},
                 {'hidden': True}, {'parentUid': 'p1'},
                 {'event': {'onClick': {'action': 'navigate'}}},
                 {'behaviour': {'position': 'fixed'}},
                 {'handoff': {'note': 'x'}}, {'templateNode': True}):
        node = _node('a', label='Heading')
        node.update(over)
        assert content_hash.content_hash(node) == base, over


def test_sibling_edits_leave_other_hashes_untouched():
    """The core guarantee: editing one element must not move its siblings."""
    nodes = [_node('a', sx=0.0, sy=0.0), _node('b', sx=0.5, sy=0.5),
             _node('c', sx=0.1, sy=0.8)]
    before = content_hash.hash_tree(nodes)
    after = content_hash.hash_tree([
        _node('a', sx=0.0, sy=0.0),
        _node('b', sx=0.5, sy=0.5, caption='Changed text'),
        _node('c', sx=0.1, sy=0.8)])
    assert before['a'] == after['a']
    assert before['c'] == after['c']
    assert before['b']['hash'] != after['b']['hash']


def test_child_changes_move_parent_hash():
    """Children are part of a parent's identity."""
    nodes = [_node('parent', sx=0.0, sy=0.0, sw=1.0, sh=1.0),
             _node('child', sx=0.1, sy=0.1, parentUid='parent')]
    before = content_hash.hash_tree(nodes)
    after = content_hash.hash_tree([
        _node('parent', sx=0.0, sy=0.0, sw=1.0, sh=1.0),
        _node('child', sx=0.6, sy=0.1, parentUid='parent')])
    assert before['parent']['hash'] != after['parent']['hash']
    assert before['child']['hash'] != after['child']['hash']


def test_children_order_does_not_matter():
    """Canvas order decides child order, not list order."""
    ordered = [_node('p', sx=0.0, sy=0.0), _node('a', sx=0.9, sy=0.9, parentUid='p'),
               _node('b', sx=0.1, sy=0.1, parentUid='p')]
    shuffled = [ordered[0], ordered[2], ordered[1]]
    assert content_hash.hash_tree(ordered)['p']['hash'] == \
        content_hash.hash_tree(shuffled)['p']['hash']


def test_attach_hashes_adds_fields_without_mutating_input():
    nodes = [_node('a'), _node('b')]
    out = content_hash.attach_hashes(nodes)
    assert 'id' not in nodes[0] and 'contentHash' not in nodes[0]
    assert out[0]['id'].startswith('sec-')
    assert len(out[0]['contentHash']) == 16


def test_ir_items_carry_ids_and_hashes():
    d = design(nodes={'uid': 'n1'})
    ir = design_ir.build_ir('Demo', d, sr.resolve(d['stack']))
    item = ir['items'][0]
    assert item['id'].startswith('sec-')
    assert item['contentHash']


def test_manifest_exposes_ids_and_hashes(tmp_path):
    import json
    from design_editor import stack_export
    stack_export.write_folder(tmp_path, 'Demo', design())
    manifest = json.loads((tmp_path / 'demo' / 'design-manifest.json').read_text())
    item = manifest['items'][0]
    assert item['id'].startswith('sec-')
    assert item['contentHash']


def test_exported_markup_carries_stable_id(tmp_path):
    import re
    from design_editor import stack_export
    stack_export.write_folder(tmp_path, 'Demo', design())
    html = (tmp_path / 'demo' / 'pages' / 'home' / 'index.html').read_text()
    ids = re.findall(r'id="(sec-[0-9a-f]+)"', html)
    assert ids, 'no content-addressed id in exported markup'
