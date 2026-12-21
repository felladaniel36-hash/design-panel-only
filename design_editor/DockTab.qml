import QtQuick
import QtQuick.Controls

TabButton {
    id: dockTabButton
    font.pixelSize: 11
    background: Rectangle { radius: 6; color: dockTabButton.checked ? panelTheme.accent : dockTabButton.hovered ? panelTheme.hover : "transparent"; border.width: dockTabButton.visualFocus ? 1 : 0; border.color: panelTheme.accent }
    contentItem: Text { text: dockTabButton.text; font: dockTabButton.font; color: dockTabButton.checked ? panelTheme.editor : panelTheme.fg_bright; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
}
