// New-page dialog: asks for a name and appends a page to the project.
// Extracted from Panel.qml; the instance keeps the id `pageDialog` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    objectName: "pageDialog"
    required property var panel
    id: root;title:"New page";modal:true;anchors.centerIn:parent;standardButtons:Dialog.Ok|Dialog.Cancel
    onOpened:{newPageName.text="Page "+(panel.pageSerial+1);newPageName.selectAll();newPageName.forceActiveFocus()}
    onAccepted:panel.addPage(newPageName.text)
    TextField {id:newPageName;width:260;placeholderText:"Page name";onAccepted:root.accept()}
}
