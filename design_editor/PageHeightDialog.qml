// Page content-height dialog: sets the scroll line on the artboard.
// Extracted from Panel.qml; the instance keeps the id `heightDialog` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root
    objectName: "pageHeightDialog"
    required property var panel
    title:"Page height";modal:true;anchors.centerIn:parent;standardButtons:Dialog.Ok|Dialog.Cancel
    onOpened:heightInput.value=panel.contentHeightPx
    onAccepted:{const before=panel.contentHeightPx;panel.setContentHeight(heightInput.value);if(panel.contentHeightPx<before)panel.clampPagePan()}
    contentItem:ColumnLayout {
        Label{text:"Content height (px)"}
        SpinBox {id:heightInput;from:panel.deviceHeight;to:4000;stepSize:4;editable:true}
        Label{text:"First screen: "+panel.deviceHeight+" px. The line marks where scrolling begins."}
    }
}
