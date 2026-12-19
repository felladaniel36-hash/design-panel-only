import json
from PySide6.QtCore import QObject, Slot
from .rectangle_tool import RectangleTool, rectangle_nodes


class RectangleController(QObject):
    def __init__(self):
        super().__init__(); self.tool=RectangleTool()

    @Slot(float,float,bool)
    def press(self,x,y,angled): self.tool.press(x,y,angled)

    @Slot(float,float,bool,bool,result=str)
    def preview(self,x,y,shift,ctrl): return json.dumps(self.tool.preview(x,y,shift,ctrl))

    @Slot(float,float,bool,bool,result=str)
    def release(self,x,y,shift,ctrl):
        result=self.tool.release(x,y,shift,ctrl)
        return json.dumps(dict(rect=result,stage=self.tool.stage))

    @Slot(float,float,float,result=str)
    def vector(self,w,h,r): return json.dumps(dict(closed=True,nodes=rectangle_nodes(w,h,r)))

    @Slot()
    def cancel(self): self.tool.cancel()
