// Rename-page dialog for the active page.
// Extracted from Panel.qml; the instance keeps the id `pageRenameDialog` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    required property var panel
    id: root;objectName:"pageRenameDialog";title:"Rename page";modal:true;anchors.centerIn:parent
    standardButtons:Dialog.Ok|Dialog.Cancel
    onOpened:{renamePageField.text=panel.pages[panel.activePage]?panel.pages[panel.activePage].name:"";renamePageField.selectAll();renamePageField.forceActiveFocus()}
    onAccepted:panel.renamePage(panel.activePage,renamePageField.text)
    TextField {id:renamePageField;objectName:"pageRenameField";width:260;placeholderText:"Page name";onAccepted:root.accept()}
}
