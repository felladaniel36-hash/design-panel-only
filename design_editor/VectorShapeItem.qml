import QtQuick
import QtQuick.Shapes as VS
import "vector.js" as Vector

Item {
    id: root
    required property var styleData
    required property real unit
    readonly property var geometry: styleData && width>0 && height>0 && unit>0
        ? Vector.convert(styleData,width/unit,height/unit) : null
    readonly property real cropInset: styleData ? Math.min(width,height)*styleData.crop/100 : 0
    readonly property real leftClip: styleData ? cropInset+styleData.clipL*width : 0
    readonly property real topClip: styleData ? cropInset+styleData.clipT*height : 0
    readonly property real rightClip: styleData ? cropInset+styleData.clipR*width : 0
    readonly property real bottomClip: styleData ? cropInset+styleData.clipB*height : 0
    readonly property bool cropping: leftClip>0 || topClip>0 || rightClip>0 || bottomClip>0
    visible: !!styleData && styleData.kind!=="Text" && styleData.kind!=="Icon" && styleData.kind!=="Design Section"
    Item {
        x:root.leftClip;y:root.topClip
        width:Math.max(0,root.width-root.leftClip-root.rightClip)
        height:Math.max(0,root.height-root.topClip-root.bottomClip)
        clip:root.cropping
        VS.Shape {
            id: mesh
            x:-root.leftClip;y:-root.topClip
            width:root.width;height:root.height
            preferredRendererType: VS.Shape.CurveRenderer
            readonly property real angle: (root.styleData.direction-90)*Math.PI/180
            readonly property real dx: Math.cos(angle)*width/2
            readonly property real dy: Math.sin(angle)*height/2
            VS.ShapePath {
                strokeWidth: root.styleData.stroke>0 ? root.styleData.stroke*root.unit : -1
                strokeColor: root.styleData.outline
                capStyle: VS.ShapePath.RoundCap
                joinStyle: VS.ShapePath.RoundJoin
                fillRule: VS.ShapePath.WindingFill
                fillColor: root.geometry && root.geometry.closed && root.styleData.fill!=="None" ? root.styleData.tint : "transparent"
                fillGradient: !root.geometry || !root.geometry.closed ? null : root.styleData.fill==="Linear" ? linearPaint : root.styleData.fill==="Radial" ? radialPaint : null
                PathSvg { path: root.geometry ? Vector.svgData(root.geometry,root.width,root.height) : "" }
            }
            VS.LinearGradient {
                id: linearPaint
                x1:mesh.width/2-mesh.dx;y1:mesh.height/2-mesh.dy
                x2:mesh.width/2+mesh.dx;y2:mesh.height/2+mesh.dy
                GradientStop {position:0;color:root.styleData.tint}
                GradientStop {position:1;color:root.styleData.secondary}
            }
            VS.RadialGradient {
                id: radialPaint
                centerX:mesh.width/2;centerY:mesh.height/2
                focalX:centerX;focalY:centerY
                centerRadius:Math.max(mesh.width,mesh.height)/2
                GradientStop {position:0;color:root.styleData.tint}
                GradientStop {position:1;color:root.styleData.secondary}
            }
        }
    }
}
