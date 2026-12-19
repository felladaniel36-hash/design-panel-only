"""Debounced live preview over the active page and selection.

The preview is *not* a second renderer: it calls
``export_design.render_selection_preview``, which is the same
``page_document`` / ``_render_page`` path the full export uses, over a
page-scoped design payload. QML fires a request on every selection or scene
change; the timer coalesces bursts into one render per quiet period.
"""
import json

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from . import export_design


class LivePreview(QObject):
    """Coalesced preview renderer (300–500 ms quiet period)."""

    previewReady = Signal(str, str)   # request_id, html
    summaryReady = Signal(str, str)   # request_id, plain-text summary

    def __init__(self, parent=None, delay_ms=400):
        super().__init__(parent)
        self._delay = max(300, min(500, int(delay_ms)))
        self._pending = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self._delay)
        self._timer.timeout.connect(self._flush)
        self._closed = False

    @property
    def delay(self):
        return self._delay

    @Slot(str, str, str)
    def request(self, request_id, title, payload):
        """Queue a preview; restarting the timer coalesces a burst."""
        if self._closed:
            return None
        self._pending = (str(request_id), str(title), payload)
        self._timer.start()
        return None

    @Slot()
    def flush(self):
        if self._closed:
            return
        self._timer.stop()
        self._flush()

    @Slot()
    def cancel(self):
        """Drop the queued preview and stop the timer (e.g. project switch).

        Nothing emits after this returns until a new request arrives.
        """
        self._timer.stop()
        self._pending = None

    @Slot()
    def shutdown(self):
        """Final teardown: cancel and refuse all later requests."""
        self.cancel()
        self._closed = True

    @property
    def closed(self):
        return self._closed

    def _flush(self):
        if self._closed or self._pending is None:
            return
        request_id, title, payload = self._pending
        self._pending = None
        try:
            data = json.loads(payload)
            design = data['design']
            page = data['page']
            nodes = data.get('nodes')
            html = export_design.render_selection_preview(title, design, page, nodes)
            summary = export_design.preview_summary(design, page, nodes)
        except Exception as exc:  # pragma: no cover - defensive boundary
            html = f'<!-- live preview failed: {exc} -->'
            summary = f'Preview unavailable: {exc}'
        self.previewReady.emit(request_id, html)
        self.summaryReady.emit(request_id, summary)
