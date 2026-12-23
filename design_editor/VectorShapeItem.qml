import QtQuick
import QtQuick.Shapes as VS
import "vector.js" as Vector

Item {
    id: root
    required property var styleData
    // Step 29 (B2): colour sanitiser. Valid 3/6/8-hex or Qt-named colour
    // passes through; empty/unparseable -> "" (callers pick an explicit
    // fallback). An invalid colour string used to evaluate to an invalid
    // QColor = opaque black (#ff000000) — the Step-28 tint landmine
    // (fill:"Solid" + tint "" / "not-a-color" / "#12345").
    readonly property string _namedColorList: ",aliceblue,antiquewhite,aqua,aquamarine,azure,beige,bisque,black,blanchedalmond,blue,blueviolet,brown,burlywood,cadetblue,chartreuse,chocolate,coral,cornflowerblue,cornsilk,crimson,cyan,darkblue,darkcyan,darkgoldenrod,darkgray,darkgreen,darkgrey,darkkhaki,darkmagenta,darkolivegreen,darkorange,darkorchid,darkred,darksalmon,darkseagreen,darkslateblue,darkslategreen,darkturquoise,darkviolet,deeppink,deepskyblue,dimgray,dimgrey,dodgerblue,firebrick,floralwhite,forestgreen,fuchsia,gainsboro,ghostwhite,gold,goldenrod,gray,green,greenyellow,grey,honeydew,hotpink,indianred,indigo,ivory,khaki,lavender,lavenderblush,lawngreen,lemonchiffon,lightblue,lightcoral,lightcyan,lightgoldenrodyellow,lightgray,lightgreen,lightgrey,lightpink,lightsalmon,lightseagreen,lightskyblue,lightslateblue,lightslategray,lightsteelblue,lightyellow,lime,limegreen,linen,magenta,maroon,mediumaquamarine,mediumblue,mediumorchid,mediumpurple,mediumseagreen,mediumslateblue,mediumspringgreen,mediumturquoise,mediumvioletred,midnightblue,mintcream,mistyrose,moccasin,navajowhite,navy,oldlace,olive,olivedrab,orange,orangered,orchid,palegoldenrod,palegreen,paleturquoise,palevioletred,papayawhip,peachpuff,peru,pink,plum,powderblue,purple,rebeccapurple,red,rosybrown,royalblue,saddlebrown,salmon,sandybrown,seagreen,seashell,sienna,silver,skyblue,slateblue,slategray,snow,springgreen,steelblue,tan,teal,thistle,tomato,turquoise,violet,wheat,white,whitesmoke,yellow,yellowgreen,"
    property bool _warnedBadFill: false
    function _normColor(value) {
        var s = (value === undefined || value === null) ? "" : String(value).trim().toLowerCase()
        if (/^#(?:[0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/.test(s)) return s
        if (s.length === 0) return ""
        return root._namedColorList.indexOf("," + s + ",") >= 0 ? s : ""
    }
    function _tintColor() {
        var t = root._normColor(root.styleData.tint)
        if (t.length > 0) return t
        if (root.styleData.fill === "Solid" && !root._warnedBadFill) {
            root._warnedBadFill = true
            console.warn("VectorShapeItem: unparseable tint " + JSON.stringify(root.styleData.tint)
                + " with fill=Solid — using transparent (was: opaque black)")
        }
        return "#00000000"
    }
    required property real unit
    readonly property var geometry: styleData && width>0 && height>0 && unit>0
        ? Vector.convert(styleData,width/unit,height/unit) : null
    readonly property real cropInset: styleData ? Math.min(width,height)*styleData.crop/100 : 0
    readonly property real leftClip: styleData ? cropInset+styleData.clipL*width : 0
    readonly property real topClip: styleData ? cropInset+styleData.clipT*height : 0
    readonly property real rightClip: styleData ? cropInset+styleData.clipR*width : 0
    readonly property real bottomClip: styleData ? cropInset+styleData.clipB*height : 0
    readonly property bool cropping: leftClip>0 || topClip>0 || rightClip>0 || bottomClip>0
    // Step 38c (T8): Out mode paints OUTSIDE the marquee rect — keep = node
    // box − inset rect = exactly 4 axis-aligned strips. D6: one shared path
    // string (parsed once), four ShapePaths in the Repeater below.
    readonly property bool outMode: styleData && styleData.cropMode==="Out"
    readonly property bool outStrips: outMode && cropping
    readonly property string outPath: geometry ? Vector.svgData(geometry,width,height) : ""
    function stripRects(){
        const l=leftClip, t=topClip, r=width-rightClip, b=height-bottomClip, out=[]
        if(l>0&&height>0) out.push([0,0,l,height])
        if(width-r>0&&height>0) out.push([r,0,width-r,height])
        if(t>0&&r-l>0) out.push([l,t,r-l,t])
        if(height-b>0&&r-l>0) out.push([l,b,r-l,height-b])
        return out
    }
    visible: !!styleData && styleData.kind!=="Text" && styleData.kind!=="Icon" && styleData.kind!=="Design Section"
    // Step 38c: Out keep-region = 4 strips (Item.clip is rect-only, so the
    // ring is decomposed into the four axis-aligned rectangles — each an
    // Item{clip:true} holding the Shape offset back over the node).
    Item {
        visible: root.outStrips
        Repeater {
            model: root.outStrips ? root.stripRects() : []
            delegate: Item {
                x: modelData[0]; y: modelData[1]; width: modelData[2]; height: modelData[3]
                clip: true
                VS.Shape {
                    x: -modelData[0]; y: -modelData[1]
                    width: root.width; height: root.height
                    VS.ShapePath {
                        strokeWidth: root.styleData.stroke>0 ? root.styleData.stroke*root.unit : -1
                        strokeColor: root._normColor(root.styleData.outline) || "#000000"
                        capStyle: VS.ShapePath.RoundCap
                        joinStyle: VS.ShapePath.RoundJoin
                        fillRule: VS.ShapePath.WindingFill
                        fillColor: root.geometry && root.geometry.closed && root.styleData.fill!=="None" ? root._tintColor() : "#00000000"
                        fillGradient: !root.geometry || !root.geometry.closed ? null : root.styleData.fill==="Linear" ? linearPaint : root.styleData.fill==="Radial" ? radialPaint : null
                        PathSvg { path: root.outPath }
                    }
                }
            }
        }
    }
    Item {
        x:root.leftClip;y:root.topClip
        width:Math.max(0,root.width-root.leftClip-root.rightClip)
        height:Math.max(0,root.height-root.topClip-root.bottomClip)
        clip:root.cropping
        visible:!root.outStrips
        VS.Shape {
            id: mesh
            x:-root.leftClip;y:-root.topClip
            width:root.width;height:root.height
            readonly property real angle: (root.styleData.direction-90)*Math.PI/180
            readonly property real dx: Math.cos(angle)*width/2
            readonly property real dy: Math.sin(angle)*height/2
            VS.ShapePath {
                strokeWidth: root.styleData.stroke>0 ? root.styleData.stroke*root.unit : -1
                // Step 29: invalid outline lands on the declared black
                // (#000000), never an invalid QColor (same class as tint).
                strokeColor: root._normColor(root.styleData.outline) || "#000000"
                capStyle: VS.ShapePath.RoundCap
                joinStyle: VS.ShapePath.RoundJoin
                fillRule: VS.ShapePath.WindingFill
                // Step 29 (B2): explicit transparent on both branches — no
                // `transparent` keyword; Solid + unparseable tint is a
                // one-shot-warned #00000000, never opaque black (#ff000000).
                fillColor: root.geometry && root.geometry.closed && root.styleData.fill!=="None" ? root._tintColor() : "#00000000"
                fillGradient: !root.geometry || !root.geometry.closed ? null : root.styleData.fill==="Linear" ? linearPaint : root.styleData.fill==="Radial" ? radialPaint : null
                PathSvg { path: root.geometry ? Vector.svgData(root.geometry,root.width,root.height) : "" }
            }
            VS.LinearGradient {
                id: linearPaint
                x1:mesh.width/2-mesh.dx;y1:mesh.height/2-mesh.dy
                x2:mesh.width/2+mesh.dx;y2:mesh.height/2+mesh.dy
                GradientStop {position:0;color:root._normColor(root.styleData.tint) || "#00000000"}
                GradientStop {position:1;color:root._normColor(root.styleData.secondary) || "#00000000"}
            }
            VS.RadialGradient {
                id: radialPaint
                centerX:mesh.width/2;centerY:mesh.height/2
                focalX:centerX;focalY:centerY
                centerRadius:Math.max(mesh.width,mesh.height)/2
                GradientStop {position:0;color:root._normColor(root.styleData.tint) || "#00000000"}
                GradientStop {position:1;color:root._normColor(root.styleData.secondary) || "#00000000"}
            }
        }
    }
}
