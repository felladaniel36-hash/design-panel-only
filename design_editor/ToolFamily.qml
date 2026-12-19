pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Shapes as VS
import "glyphs.js" as Glyphs

Item {
    id: family
    required property var tools
    required property string activeTool
    readonly property bool grouped: tools.length > 1
    readonly property bool active: tools[0] === activeTool
    signal toolChosen(string name)
    width: 24
    height: 25

    function glyphName(name) { return name.toLowerCase().replace(/ /g,"-") }
    function glyphFor(name) { return Glyphs.symbols[glyphName(name)] || "" }
    function choose(name) { toolChosen(name) }

    StudioButton {
        objectName: "tool-" + family.tools[0]
        anchors.fill: parent
        hint: family.tools[0] === "Select" ? "Select / Pick" : family.tools[0]
        active: family.active || flyout.visible
        padding:2
        iconName:family.glyphName(family.tools[0])
        iconSize:16
        onClicked: family.choose(family.tools[0])
        onPressAndHold: if (family.grouped) flyout.open()
    }
    ToolButton {
        id: option
        visible: family.grouped
        width: 11; height: 11
        anchors.right: parent.right; anchors.bottom: parent.bottom
        padding: 0; hoverEnabled: true
        Accessible.name: family.tools[0] + " tool options"
        ToolTip.visible: hovered && !flyout.visible
        ToolTip.text: "More " + family.tools[0].toLowerCase() + " tools"
        background: Rectangle { radius: 3; color: option.hovered || flyout.visible ? panelTheme.hover : "transparent" }
        contentItem: VS.Shape {
            VS.ShapePath { fillColor:"transparent";strokeColor:family.active?panelTheme.editor:panelTheme.fg;strokeWidth:1.2;capStyle:VS.ShapePath.RoundCap;joinStyle:VS.ShapePath.RoundJoin; PathSvg { path:"M3 4 L6 7 L3 10" } }
        }
        onClicked: flyout.open()
    }
    Menu {
        id: flyout
        x: family.width + 2; y: 0
        title: family.tools[0] + " tools"
        Instantiator {
            model: family.grouped ? family.tools : []
            delegate: MenuItem {
                id: optionItem
                required property string modelData
                text: modelData
                contentItem: Row {
                    spacing: 7
                    VectorGlyph {width:18;height:18;pathData:family.glyphFor(optionItem.modelData);ink:panelTheme.fg;weight:1.8}
                    Label {text:optionItem.modelData}
                }
                checkable: true
                checked: family.activeTool === optionItem.modelData
                onTriggered: family.choose(optionItem.modelData)
            }
            onObjectAdded: function(index, object) { flyout.insertItem(index,object) }
            onObjectRemoved: function(index, object) { flyout.removeItem(object) }
        }
    }
}
