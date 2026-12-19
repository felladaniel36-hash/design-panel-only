"""Live preview: same renderer as export, coalesced by a debounce timer."""

import json
import time

import pytest

from design_editor import export_design
from design_editor import live_preview

from helpers import FULL_NODE, design


def _page(nodes=None, name='Home', width=1440, height=810, pid='p1'):
    return {'id': pid, 'name': name, 'width': width, 'height': height,
            'nodes': nodes if nodes is not None else [dict(FULL_NODE, uid='n1')]}


def _spin(app, ms):
    """Process events until ``ms`` have elapsed."""
    deadline = time.monotonic() + ms / 1000.0
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)


def test_preview_uses_the_export_renderer():
    """The preview is the page_document path, not a parallel renderer."""
    d = design(nodes={'uid': 'n1'})
    page = _page()
    preview = export_design.render_selection_preview('Demo', d, page)
    assert '<!doctype html>' in preview
    assert 'canvas-page' in preview


def test_preview_restricts_to_selection():
    d = design(nodes={'uid': 'n1'})
    nodes = [dict(FULL_NODE, uid='a', caption='AAA', label='A'),
             dict(FULL_NODE, uid='b', caption='BBB', label='B')]
    page = _page(nodes)
    preview = export_design.render_selection_preview('Demo', d, page,
                                                    [nodes[0]])
    assert 'AAA' in preview
    assert 'BBB' not in preview


def test_preview_summary_reports_geometry():
    d = design(nodes={'uid': 'n1'})
    summary = export_design.preview_summary(d, _page())
    assert 'Home' in summary
    assert '1440×810' in summary
    assert '12 cols' in summary


def test_preview_summary_mobile_viewport():
    d = design(mobile=True, page_width=390, page_height=844)
    summary = export_design.preview_summary(d, _page(width=390, height=844))
    assert '390×844' in summary
    assert '4 cols' in summary


def _controller(delay=300):
    controller = live_preview.LivePreview(delay_ms=delay)
    return controller


def test_preview_coalesces_a_burst(qapp):
    controller = _controller(delay=300)
    emitted = []
    controller.previewReady.connect(lambda rid, html: emitted.append(rid))
    payload = json.dumps({'design': design(), 'page': _page(), 'nodes': None})
    for _ in range(5):
        controller.request('r', 'Demo', payload)
        _spin(qapp, 30)
    assert emitted == [], 'rendered before the quiet period elapsed'
    _spin(qapp, 500)
    assert emitted == ['r'], f'expected one coalesced render, got {emitted}'


def test_preview_delay_is_clamped_to_the_contract(qapp):
    assert live_preview.LivePreview(delay_ms=10).delay == 300
    assert live_preview.LivePreview(delay_ms=9000).delay == 500
    assert live_preview.LivePreview(delay_ms=400).delay == 400


def test_preview_emits_both_signals(qapp):
    controller = _controller(delay=300)
    html_out, summary_out = [], []
    controller.previewReady.connect(lambda rid, html: html_out.append(html))
    controller.summaryReady.connect(lambda rid, text: summary_out.append(text))
    controller.request('r', 'Demo', json.dumps({'design': design(),
                                                 'page': _page(), 'nodes': None}))
    _spin(qapp, 500)
    assert len(html_out) == 1 and '<!doctype html>' in html_out[0]
    assert len(summary_out) == 1 and 'Home' in summary_out[0]


def _request_args():
    return ('r', 'Demo', json.dumps({'design': design(), 'page': _page(),
                                     'nodes': None}))


def test_cancel_prevents_pending_preview(qapp):
    controller = _controller(delay=300)
    seen = []
    controller.previewReady.connect(lambda rid, html: seen.append(rid))
    controller.request(*_request_args())
    controller.cancel()
    _spin(qapp, 700)
    assert seen == []


def test_shutdown_stops_timer_and_refuses_new_requests(qapp):
    controller = _controller(delay=300)
    seen = []
    controller.summaryReady.connect(lambda rid, text: seen.append(rid))
    controller.request(*_request_args())
    controller.shutdown()
    controller.request(*_request_args())
    _spin(qapp, 700)
    assert seen == []
    assert controller.closed is True


def test_backend_shutdown_stops_live_preview(qapp, tmp_path):
    from PySide6.QtQml import QQmlApplicationEngine
    from design_editor.backend import EditorBackend
    engine = QQmlApplicationEngine()
    backend = EditorBackend(engine)
    seen = []
    backend.live_preview.previewReady.connect(lambda rid, html: seen.append(rid))
    backend.live_preview.request(*_request_args())
    backend.shutdown()
    _spin(qapp, 700)
    assert seen == []
    assert backend.live_preview.closed is True
