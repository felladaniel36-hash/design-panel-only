import QtQuick
import QtQuick.Shapes as VS

Item {
    id:root
    property string layoutSpec:""
    property color fill:"black"
    property color outline:"black"
    property real stroke:0
    readonly property var layoutData: layoutSpec&&curvedTextBackend?JSON.parse(curvedTextBackend.geometry(layoutSpec)):{path:"",box:[0,0,0,0]}
    readonly property rect inkBounds:Qt.rect(layoutData.box[0],layoutData.box[1],layoutData.box[2],layoutData.box[3])
    VS.Shape {
        anchors.fill:parent
        preferredRendererType:VS.Shape.CurveRenderer
        VS.ShapePath {
            fillRule:VS.ShapePath.WindingFill
            fillColor:root.fill;strokeColor:root.outline;strokeWidth:root.stroke>0?root.stroke:-1
            joinStyle:VS.ShapePath.RoundJoin
            PathSvg { path:root.layoutData.path }
        }
    }
}
