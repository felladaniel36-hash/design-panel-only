// Developer-handoff export dialog (writes an HTML handoff report).
// Extracted from Panel.qml; the instance keeps the id `handoffExport` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

FileDialog {
    required property var panel
    objectName: "handoffExport"
    id: root;title:"Export developer handoff";fileMode:FileDialog.SaveFile
    nameFilters:["HTML files (*.html)"];defaultSuffix:"html"
    onAccepted:panel.exportMessage=panel.exportHandoff(selectedFile)
}
