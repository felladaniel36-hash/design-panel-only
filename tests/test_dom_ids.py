"""Regression: identical canonical content must not collide in the DOM."""
import re

from design_editor import export_design
from tests.helpers import FULL_NODE, design


def _page_html(nodes):
    d = design(nodes=None)
    d['pages'][0]['nodes'] = nodes
    d['items'] = nodes
    return export_design.page_document('T', d, d['pages'][0])


def _twins(uid):
    # Same content, different uid and label: the content hash is equal.
    return dict(FULL_NODE, uid=uid, label=uid, sx=0.1, sy=0.1, sw=0.2, sh=0.1,
                text='Same', kind='Shape', type='rectangle', parentUid='')


def test_identical_content_gets_unique_dom_ids_and_shared_hash():
    body = _page_html([_twins('a'), _twins('b')])
    hashes = re.findall(r'data-section-hash="([^"]+)"', body)
    ids = re.findall(r' id="(sec-[^"]+)"', body)
    assert len(hashes) == 2 and hashes[0] == hashes[1]
    assert len(ids) == 2
    assert len(set(ids)) == 2, ids
    assert ids[0] == 'sec-' + hashes[0][:12]
    assert ids[1] == ids[0] + '-2'


def test_distinct_content_keeps_unsuffixed_ids():
    other = dict(_twins('b'), sx=0.5)
    body = _page_html([_twins('a'), other])
    ids = re.findall(r' id="(sec-[^"]+)"', body)
    assert len(set(ids)) == 2
    assert not any(i.endswith('-2') for i in ids)
