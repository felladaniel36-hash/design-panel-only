// Save-project file dialog (writes the project envelope as JSON).
// Extracted from Panel.qml; the instance keeps the id `projectSave` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

FileDialog {
    required property var panel
    objectName: "projectSave"
    id: root; title: "Save design project"; fileMode: FileDialog.SaveFile
    defaultSuffix: "json"; nameFilters: ["Design project (*.json)"]
    onAccepted: panel.exportMessage = panel.saveProjectTo(selectedFile)
}
