pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes as VS

Item {
    id:root
    required property var bounds
    required property var grid
    property bool paper:true
    property bool columns:true
    property bool showBaseline:false
    property string pageName:""
    x:bounds.x;y:bounds.y;width:bounds.w;height:bounds.h
    Rectangle {
        anchors.fill:parent;anchors.margins:-3
        visible:root.paper;color:panelTheme.panel;border.color:panelTheme.border
    }
    Rectangle {anchors.fill:parent;color:root.paper?"white":"transparent";border.color:"#8b8b8b"}
    Item {
        anchors.fill:parent;visible:root.columns
        Rectangle {width:root.grid.x[0]*root.width;height:root.height;color:"#135f53b4"}
        Rectangle {x:root.grid.x[root.grid.x.length-1]*root.width;width:root.width-x;height:root.height;color:"#135f53b4"}
        Repeater {
            model:root.grid.cols
            delegate:Rectangle {
                required property int index
                x:root.grid.x[2*index]*root.width;y:root.grid.y[0]*root.height
                width:(root.grid.x[2*index+1]-root.grid.x[2*index])*root.width
                height:(root.grid.y[root.grid.y.length-1]-root.grid.y[0])*root.height
                color:"#186755e7"
            }
        }
    }
    VS.Shape {
        anchors.fill:parent;visible:root.showBaseline
        preferredRendererType:VS.Shape.CurveRenderer
        VS.ShapePath {
            strokeColor:"#d8dfed";strokeWidth:0.6;fillColor:"transparent"
            PathSvg {
                path:{
                    if(!root.showBaseline)return ""
                    const g=root.grid,l=g.x[0]*root.width,r=g.x[g.x.length-1]*root.width
                    let paths=[]
                    for(let i=0;i<g.y.length;i+=2){const y=g.y[i]*root.height;paths.push("M"+l+" "+y+" H"+r)}
                    return paths.join(" ")
                }
            }
        }
    }
    Rectangle {visible:root.bounds.fold<root.height-.5;y:root.bounds.fold;width:root.width;height:1;color:"#949bb0"}
    Column {
        anchors.bottom:parent.top;anchors.bottomMargin:7;spacing:2
        Row {
            spacing:8
            Text {objectName:"artboardPageName";visible:root.pageName!=="";text:root.pageName;color:panelTheme.fg_bright;font.bold:true;font.pixelSize:14;renderType:Text.QtRendering}
            Text {visible:root.pageName!=="";text:"·";color:"#8a8a8a";font.pixelSize:14;renderType:Text.QtRendering}
            Text {text:(root.grid.w<600?"Mobile":root.grid.w<1024?"Tablet":"Desktop")+" · "+root.grid.w+"px";color:panelTheme.fg;font.bold:true;font.pixelSize:14;renderType:Text.QtRendering}
        }
        Text {visible:root.columns||root.showBaseline;text:root.grid.cols+" columns · "+Math.round(root.grid.x[0]*root.grid.w)+"px side padding · "+Math.round(root.grid.gutter)+"px gutters";color:panelTheme.fg_dim;font.pixelSize:11;renderType:Text.QtRendering}
    }
}
