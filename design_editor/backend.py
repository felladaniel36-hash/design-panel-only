"""Qt-facing controllers for the Design Editor (created on the GUI thread)."""
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtGui import QFontDatabase

from .asset_controller import AssetController
from .behaviour_controller import BehaviourController
from .canvas_controller import CanvasController
from .clipboard_controller import ClipboardController
from .curved_text import CurvedTextLayout
from .design_exporter import DesignExporter
from .rectangle_controller import RectangleController
from .shape_controller import ShapeController
from .stack_approval import StackApproval
from .live_preview import LivePreview


class EditorBackend(QObject):
    """Owns the controllers exposed to QML; no host/manager dependency."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._closed = False
        self.curved_text = CurvedTextLayout(self)
        self.exporter = DesignExporter(self)
        self.canvas = CanvasController()
        self.clipboard = ClipboardController()
        self.shape = ShapeController()
        self.rectangle = RectangleController()
        self.assets = AssetController()
        self.behaviour = BehaviourController()
        self.stack_approval = StackApproval(self)
        self.live_preview = LivePreview(self, delay_ms=400)
        for controller in (self.canvas, self.clipboard, self.shape, self.rectangle,
                           self.assets, self.behaviour):
            controller.setParent(self)
        # Register once so the editor's controls can use it without changing the
        # application's global font.
        QFontDatabase.addApplicationFont(str(Path(__file__).with_name("assets") / "Inter.ttf"))

    def expose(self, context):
        context.setContextProperty("curvedTextBackend", self.curved_text)
        context.setContextProperty("designExporter", self.exporter)
        context.setContextProperty("pickController", self.canvas)
        context.setContextProperty("objectClipboard", self.clipboard)
        context.setContextProperty("shapeController", self.shape)
        context.setContextProperty("rectangleController", self.rectangle)
        context.setContextProperty("assetBackend", self.assets)
        context.setContextProperty("behaviourController", self.behaviour)
        context.setContextProperty("stackApproval", self.stack_approval)
        context.setContextProperty("livePreview", self.live_preview)
        schema = Path(__file__).with_name("action_schema.json").read_text(encoding="utf-8")
        context.setContextProperty("actionSchemaJson", schema)

    def shutdown(self):
        if self._closed:
            return
        self._closed = True
        # Stop the live-preview timer first so no render fires after teardown.
        self.live_preview.shutdown()
        # Invalidate first, then clear queued previews without joining network I/O.
        self.assets.shutdown()
        try:
            self.clipboard.clipboard.dataChanged.disconnect(self.clipboard.changed)
        except (RuntimeError, TypeError):
            pass
