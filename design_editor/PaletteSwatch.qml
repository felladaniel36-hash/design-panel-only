import QtQuick
import QtQuick.Controls

Rectangle {
    id: tile
    required property string swatch
    signal applied(bool outline)
    color:swatch==="none" ? "#ffffff" : swatch
    border.width:1
    border.color:hit.containsMouse?panelTheme.accent:panelTheme.border
    Accessible.role:Accessible.Button
    Accessible.name:swatch==="none"?"No color":swatch
    ToolTip.visible:hit.containsMouse
    ToolTip.delay:350
    ToolTip.text:swatch==="none"?"No color · Left: remove fill · Right: remove outline":"Left: set fill · Right: set outline"
    VectorGlyph {
        anchors.fill:parent;visible:tile.swatch==="none"
        pathData:"M3 21 L21 3";ink:"#ed273b";weight:2
    }
    MouseArea {
        id:hit;anchors.fill:parent;hoverEnabled:true
        acceptedButtons:Qt.LeftButton|Qt.RightButton
        onClicked:function(mouse){tile.applied(mouse.button===Qt.RightButton)}
    }
}
