"""Reopening a minimal project restores canonical defaults without twin drift."""
import json

from design_editor import node_defaults, project_io

from tests.test_project_io import _project


def _minimal_doc(tmp_path):
    doc = _project(tmp_path)
    doc['pages'][0]['nodes'] = [{'uid': 'n1', 'kind': 'Text', 'sx': 0.0,
                                 'sy': 0.0, 'sw': 0.5, 'sh': 0.2}]
    return doc


def test_reopen_fills_defaults_and_keeps_identity(tmp_path):
    path = tmp_path / 'min.json'
    project_io.save_project(_minimal_doc(tmp_path), path)
    doc, warnings = project_io.load_project(path)
    node = doc['pages'][0]['nodes'][0]
    assert warnings == []
    assert node['uid'] == 'n1'
    assert node['padding'] == node_defaults.DEFAULTS['padding']
    assert node['caption'] == node_defaults.DEFAULTS['caption']
    assert isinstance(node['event'], dict) and isinstance(node['handoff'], dict)


def test_reopen_never_reintroduces_twin_strings(tmp_path):
    path = tmp_path / 'min.json'
    project_io.save_project(_minimal_doc(tmp_path), path)
    doc, _ = project_io.load_project(path)
    project_io.save_project(doc, path)
    raw = json.loads(path.read_text())['pages'][0]['nodes'][0]
    for key in ('eventJson', 'behaviourJson', 'handoffJson'):
        assert key not in raw


def test_defaults_fill_is_idempotent(tmp_path):
    path = tmp_path / 'min.json'
    project_io.save_project(_minimal_doc(tmp_path), path)
    first = path.read_text()
    doc, _ = project_io.load_project(path)
    project_io.save_project(doc, path)
    assert path.read_text() == first


def test_missing_uid_is_not_synthesized(tmp_path):
    node = project_io.canonicalize_node({'kind': 'Text', 'sx': 0, 'sy': 0,
                                         'sw': 0.1, 'sh': 0.1})
    assert 'uid' not in node
