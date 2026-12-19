"""Native clipboard transport for editable Arena canvas layers."""
import json
import math

from PySide6.QtCore import QObject, Property, QMimeData, Signal, Slot
from PySide6.QtGui import QGuiApplication

MIME = 'application/x-arena-vector-layers+json'
MAX_BYTES = 16 * 1024 * 1024


def valid_payload(data):
    if not isinstance(data, dict) or data.get('version') != 1:
        return False
    layers = data.get('layers')
    if not isinstance(layers, list) or not 0 < len(layers) <= 10000:
        return False

    def number(x):
        return type(x) in (int, float) and abs(x) <= 100000 and math.isfinite(x)

    if any(not number(data.get(k)) or data[k] <= 0 for k in ('width', 'height')):
        return False
    ids = set()
    for layer in layers:
        if not isinstance(layer, dict) or not isinstance(layer.get('uid'), str) or not layer['uid'] or layer['uid'] in ids:
            return False
        if not isinstance(layer.get('kind'), str) or not all(number(layer.get(k)) for k in ('sx','sy','sw','sh')):
            return False
        ids.add(layer['uid'])
    roots = data.get('roots')
    return isinstance(roots, list) and bool(roots) and all(isinstance(i,str) and i in ids for i in roots)


class ClipboardController(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.clipboard = QGuiApplication.clipboard()
        self.clipboard.dataChanged.connect(self.changed)

    @Property(bool, notify=changed)
    def hasLayers(self):
        mime = self.clipboard.mimeData()
        return bool(mime and mime.hasFormat(MIME))

    @Slot(str, result=bool)
    def copy(self, payload):
        raw = payload.encode('utf-8')
        if len(raw) > MAX_BYTES or not valid_payload(json.loads(payload)):
            return False
        mime = QMimeData()
        mime.setData(MIME, raw)
        self.clipboard.setMimeData(mime)
        return True

    @Slot(result=str)
    def read(self):
        mime = self.clipboard.mimeData()
        if not mime or not mime.hasFormat(MIME):
            return ''
        raw = mime.data(MIME)
        if len(raw) > MAX_BYTES:
            return ''
        try:
            payload = bytes(raw).decode('utf-8')
            return payload if valid_payload(json.loads(payload)) else ''
        except (ValueError, RecursionError):
            return ''
