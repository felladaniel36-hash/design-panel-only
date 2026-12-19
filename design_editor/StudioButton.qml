import QtQuick
import QtQuick.Controls
import "glyphs.js" as Glyphs

ToolButton {
    id: control
    property string hint: text
    property bool active: checked
    property string iconName: ""
    property string endIconName: ""
    property real iconSize: 16
    readonly property color iconColor: active ? panelTheme.editor : enabled ? panelTheme.fg_bright : panelTheme.fg_faint
    implicitWidth: Math.max(25, captionMeasure.advanceWidth + (iconName ? iconSize + (text ? 5 : 0) : 0) + (endIconName ? 12 + (text ? 4 : 0) : 0) + leftPadding + rightPadding + (text ? 3 : 0), implicitContentWidth + leftPadding + rightPadding)
    TextMetrics { id: captionMeasure; font: control.font; text: control.text }
    implicitHeight: 24
    Accessible.name: hint
    ToolTip.visible: hovered && hint !== ""
    ToolTip.delay: 400
    ToolTip.text: hint
    contentItem: Item {
        implicitWidth: control.iconName || control.endIconName ? (control.iconName ? control.iconSize : 0) + (control.endIconName ? 12 : 0) + (control.text ? captionMeasure.advanceWidth + 5 : 0) : captionMeasure.advanceWidth
        implicitHeight: control.iconSize
        Row {
            anchors.centerIn: parent
            spacing: 5
            VectorGlyph { visible: control.iconName !== ""; width: control.iconSize; height: control.iconSize; pathData: Glyphs.symbols[control.iconName] || ""; ink: control.iconColor; weight: 1.9 }
            Text {
                visible: control.text !== ""
                text: control.text
                font: control.font
                color: control.iconColor
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
            VectorGlyph { visible: control.endIconName !== ""; width: 12; height: 12; pathData: Glyphs.symbols[control.endIconName] || ""; ink: control.iconColor; weight: 2 }
        }
    }
    background: Rectangle {
        radius: 6
        color: control.active ? panelTheme.accent : control.hovered ? panelTheme.hover : "transparent"
        border.width: control.active || control.visualFocus ? 1 : 0
        border.color: control.active ? panelTheme.accent_bright : control.visualFocus ? panelTheme.accent : "transparent"
    }
}
