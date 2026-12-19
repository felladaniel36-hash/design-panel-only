// Rotation-angle dialog for the selection (degrees, negative = counterclockwise).
// Extracted from Panel.qml; the instance keeps the id `rotationDialog` there.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root
    objectName: "rotationDialog"
    required property var panel
    required property var shapes
    title:"Rotation angle";modal:true;anchors.centerIn:parent
    standardButtons:Dialog.Ok|Dialog.Cancel
    onOpened:{
        const ref=panel.rotationReference()
        const angle=ref<0?0:shapes.get(ref).angle
        angleInput.text=((angle%360+540)%360-180).toLocaleString(Qt.locale(),"f",2)
        angleInput.forceActiveFocus();angleInput.selectAll()
    }
    onAccepted:if(angleInput.acceptableInput)panel.rotateSelectionTo(Number.fromLocaleString(Qt.locale(),angleInput.text))
    contentItem:ColumnLayout {
        Label {text:"Angle in degrees (negative turns counterclockwise)"}
        TextField {
            id:angleInput;Layout.fillWidth:true;selectByMouse:true
            validator:DoubleValidator {bottom:-36000;top:36000;decimals:3;notation:DoubleValidator.StandardNotation}
            onAccepted:if(acceptableInput)root.accept()
            Accessible.name:"Rotation angle in degrees"
        }
    }
}
