import QtQuick
import QtQuick.Shapes as VS

Item {
    id:root
    property string pathData:""
    property string filledPathData:""
    property color ink:"#202020"
    property real weight:2
    property bool halo:false
    clip: true
    readonly property real glyphScale:Math.max(0.001,Math.min(width,height)/24)
    VS.Shape {
        anchors.centerIn:parent
        width:24;height:24
        scale:root.glyphScale
        preferredRendererType:VS.Shape.CurveRenderer
        VS.ShapePath {
            fillColor:"transparent";strokeColor:"white";strokeWidth:root.halo?4.5:-1
            capStyle:VS.ShapePath.RoundCap;joinStyle:VS.ShapePath.RoundJoin
            PathSvg {path:root.halo?root.pathData:""}
        }
        VS.ShapePath {
            fillColor:root.weight>0?root.ink:"transparent";strokeWidth:-1
            PathSvg {path:root.filledPathData}
        }
        VS.ShapePath {
            fillColor:"transparent";strokeColor:root.ink;strokeWidth:root.weight>0?root.weight:-1
            capStyle:VS.ShapePath.RoundCap;joinStyle:VS.ShapePath.RoundJoin
            PathSvg {path:root.pathData}
        }
    }
}
