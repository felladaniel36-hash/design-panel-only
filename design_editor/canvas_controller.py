import json
from PySide6.QtCore import QObject, Signal, Slot
from .select_tool import SelectTool


class CanvasController(QObject):
    """Bridge Pick gesture previews into the existing QML document."""
    sceneUpdated = Signal(str)

    def __init__(self):
        super().__init__()
        self.tool = SelectTool()
        self.active = False

    @Slot(str, str, float, float, result=bool)
    def begin(self, payload, handle, x, y):
        data = json.loads(payload)
        self.active = self.tool.begin(data['nodes'], data['ids'], handle, data['mode'],
                                      x, y, data['width'], data['height'], data['pivot'], data.get('bounds'),
                                      data.get('snapRotation', True), data.get('primary'), data.get('localBounds'))
        return self.active

    @Slot(float, float, bool, bool, bool)
    def move(self, x, y, shift, alt, ctrl):
        if self.active:
            self.sceneUpdated.emit(json.dumps(self.tool.update(x, y, shift, alt, ctrl)))

    @Slot()
    def end(self):
        self.active = False

    @Slot(str, str, result=str)
    def order(self, payload, action):
        data = json.loads(payload)
        return json.dumps(self.tool.order(data['nodes'], data['ids'], action))

    @Slot(str, result=str)
    def knife(self, payload):
        from .knife_tool import cut
        data = json.loads(payload)
        return json.dumps(cut(**data))

    @Slot(str, str, result=str)
    def segments(self, scene, gesture):
        from .segment_tool import SegmentScene
        if getattr(self, '_segment_source', None) != scene:
            data = json.loads(scene)
            self._segment_scene = SegmentScene(data["objects"], data["between_nodes"])
            self._segment_source = scene
        return json.dumps(self._segment_scene.query(**json.loads(gesture)))

    @Slot(str, result=str)
    def mergePaths(self, payload):
        from .merge_paths import merge_paths
        data=json.loads(payload)
        return json.dumps(merge_paths(data["parts"], data["manual"]) if isinstance(data,dict) else merge_paths(data))

    @Slot(str, float)
    def rotateTo(self, payload, angle):
        data=json.loads(payload)
        tool=SelectTool()
        if tool.begin(data['nodes'],data['ids'],'br','rotate',0,0,data['width'],data['height'],
                      data.get('pivot'),data.get('bounds'),primary=data.get('primary')):
            self.sceneUpdated.emit(json.dumps(tool.rotate_to(angle)))
