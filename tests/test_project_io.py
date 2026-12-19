"""project_io envelope round-trips and validation."""

import json

import pytest

from design_editor import project_io


def _project(tmp_path, **over):
    doc = {
        'schema_version': 2,
        'project': {'name': 'Demo', 'stack': 'HTML + CSS + JavaScript',
                    'mode': 'Web app', 'height': 810},
        'pages': [{'id': 'p1', 'name': 'Home', 'width': 1440, 'height': 810,
                   'nodes': [{'uid': 'n1', 'kind': 'Text', 'sx': 0.0, 'sy': 0.0,
                              'sw': 0.5, 'sh': 0.2}]}],
        'assets': [],
        'activePageId': 'p1',
        'serial': 1,
        'pageSerial': 1,
    }
    doc.update(over)
    return doc


def test_v2_round_trip_is_clean(tmp_path):
    path = tmp_path / 'demo.json'
    project_io.save_project(_project(tmp_path), path)
    doc, warnings = project_io.load_project(path)
    assert warnings == []
    assert doc['project']['name'] == 'Demo'
    assert doc['pages'][0]['nodes'][0]['uid'] == 'n1'


def test_transport_twins_are_stripped_before_save(tmp_path):
    doc = _project(tmp_path)
    doc['pages'][0]['nodes'][0]['eventJson'] = '{"onClick":{}}'
    path = tmp_path / 'demo.json'
    project_io.save_project(doc, path)
    raw = json.loads(path.read_text())
    node = raw['pages'][0]['nodes'][0]
    assert 'eventJson' not in node
    assert 'event' in node


def test_v1_migrates_to_v2(tmp_path):
    v1 = {'schema_version': 1, 'name': 'Old', 'stack': 'HTML',
          'pages': [{'id': 'p1', 'name': 'Home', 'width': 1440, 'height': 810,
                     'nodes': [{'uid': 'n1', 'kind': 'Text', 'x': 100, 'y': 50,
                                'w': 200, 'h': 40}]}],
          'activePageId': 'p1'}
    path = tmp_path / 'old.json'
    path.write_text(json.dumps(v1))
    doc, warnings = project_io.load_project(path)
    assert doc['schema_version'] == 2
    node = doc['pages'][0]['nodes'][0]
    assert set(('sx', 'sy', 'sw', 'sh')) <= set(node)


def test_unknown_active_page_warns(tmp_path):
    path = tmp_path / 'demo.json'
    project_io.save_project(_project(tmp_path), path)
    doc = json.loads(path.read_text())
    doc['activePageId'] = 'missing'
    path.write_text(json.dumps(doc))
    _, warnings = project_io.load_project(path)
    assert any('no longer exists' in w for w in warnings)


def test_static_no_js_survives_save_and_reopen(tmp_path):
    """The audited export mode is part of the envelope, not dialog state."""
    doc = _project(tmp_path)
    doc['project']['static_no_js'] = True
    path = tmp_path / 'demo.json'
    project_io.save_project(doc, path)
    raw = json.loads(path.read_text())
    assert raw['project']['static_no_js'] is True
    reopened, warnings = project_io.load_project(path)
    assert warnings == []
    assert reopened['project']['static_no_js'] is True


def test_static_no_js_defaults_to_false(tmp_path):
    path = tmp_path / 'demo.json'
    project_io.save_project(_project(tmp_path), path)
    doc, _ = project_io.load_project(path)
    assert doc['project']['static_no_js'] is False


def test_duplicate_node_uid_is_rejected(tmp_path):
    doc = _project(tmp_path)
    doc['pages'][0]['nodes'].append(dict(doc['pages'][0]['nodes'][0]))
    with pytest.raises(project_io.ProjectIOError):
        project_io.save_project(doc, tmp_path / 'dup.json')
