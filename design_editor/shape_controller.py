import json
from PySide6.QtCore import QObject, Slot
from .shape_tool import ShapeTool, insert, toggle_closed


class ShapeController(QObject):
    def __init__(self):
        super().__init__()
        self.tool=ShapeTool()

    @Slot(str, str, float, float, float, float, float, bool, result=str)
    def begin(self, vector, selected, x,y,w,h,tolerance,shift):
        return json.dumps(self.tool.begin(json.loads(vector),json.loads(selected),x,y,w,h,tolerance,shift))

    @Slot(float,float,bool,result=str)
    def move(self,x,y,alt):
        return json.dumps(self.tool.update(x,y,alt))

    @Slot(float,float,result=str)
    def end(self,x,y):
        return json.dumps(self.tool.release(x,y))

    @Slot(float,float,result=str)
    def doubleClick(self,x,y):
        vector,selected=self.tool.double_click(x,y)
        return json.dumps(dict(vector=vector,selected=selected))

    @Slot(str,str,result=str)
    def deleteNodes(self,vector,selected):
        v=json.loads(vector);self.tool.delete(v,json.loads(selected));return json.dumps(v)

    @Slot(str,int,float,result=str)
    def insertPoint(self,vector,index,t):
        v=json.loads(vector)
        count=len(v['nodes'])
        if not count:return json.dumps({'vector':v,'selected':[]})
        i=max(0,min(index,count-1))
        if not v['closed']:i=min(i,max(0,count-2))
        return json.dumps({'vector':v,'selected':[insert(v,i,t)]})

    @Slot(str,result=str)
    def toggleClosed(self,vector):
        return json.dumps(toggle_closed(json.loads(vector)))
