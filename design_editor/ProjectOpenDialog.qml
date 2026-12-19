// Open-project file dialog (reads and validates a project file).
// Extracted from Panel.qml; the instance keeps the id `projectOpen` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

FileDialog {
    required property var panel
    objectName: "projectOpen"
    id: root; title: "Open design project"; nameFilters: ["Design project (*.json)"]
    onAccepted: panel.exportMessage = panel.openProjectDoc(designExporter.openProject(selectedFile),selectedFile)
}
