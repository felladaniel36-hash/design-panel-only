// Source-code export folder picker (writes the stack folder).
// Extracted from Panel.qml; the instance keeps the id `sourceFolderDialog` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

FolderDialog {
    required property var panel
    id: root;objectName:"sourceFolderDialog";title:"Export source code in project stack — choose a folder"
    onAccepted:panel.exportMessage=panel.exportSource(selectedFolder)
}
