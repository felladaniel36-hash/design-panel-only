pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: inspector
    title: "Object inspector"
    modal: true
    standardButtons: Dialog.Close
    width: 390
    height: Math.min(495, parent.height - 24)
    property var values: ({})
    signal setValue(string key, var value)
    ScrollView {
        anchors.fill: parent
        contentWidth: availableWidth
        ColumnLayout {
            width: inspector.availableWidth
            Repeater {
                model: [["angle","Rotate (°)",-360,360], ["skew","Skew (°)",-60,60], ["corner","Corner radius",0,240], ["sides","Polygon vertices",3,24], ["curve","Curve control (%)",0,100], ["direction","Gradient angle",0,360], ["stroke","Outline width",0,32], ["textStroke","Text outline width",0,8], ["shadow","Shadow offset",0,32], ["crop","Clip inset (%)",0,45], ["fontSize","Font size",8,144], ["weight","Font weight",100,900], ["leading","Line height (%)",80,250], ["motionX","End X offset",-1000,1000], ["motionY","End Y offset",-1000,1000], ["motionAngle","End rotation offset",-360,360], ["motionScale","End scale (%)",1,300], ["motionOpacity","End opacity (%)",0,100], ["duration","Animation duration (ms)",0,10000]]
                delegate: RowLayout {
                    id: numericRow
                    required property var modelData
                    Layout.fillWidth: true
                    visible: numericRow.modelData[0]==="textStroke"?inspector.values.kind==="Text":numericRow.modelData[0]!=="stroke"||inspector.values.kind!=="Text"
                    Label { text: numericRow.modelData[1]; Layout.fillWidth: true }
                    SpinBox { from: numericRow.modelData[2]; to: numericRow.modelData[3]; editable: true; value: inspector.values[numericRow.modelData[0]] || 0; onValueModified: inspector.setValue(numericRow.modelData[0], value) }
                }
            }
            Repeater {
                model: [["fill","Fill style",["None","Solid","Linear","Radial"]],["alignment","Text alignment",["Left","Center","Right"]]]
                delegate: RowLayout {
                    id: choiceRow
                    required property var modelData
                    Layout.fillWidth: true
                    Label { text: choiceRow.modelData[1]; Layout.fillWidth: true }
                    ComboBox { model: choiceRow.modelData[2]; currentIndex: Math.max(0,model.indexOf(inspector.values[choiceRow.modelData[0]])); onActivated: inspector.setValue(choiceRow.modelData[0], currentText) }
                }
            }
            Repeater {
                model: [["secondary","Second fill color"],["outline","Outline color"],["family","Font family"]]
                delegate: RowLayout {
                    id: textRow
                    required property var modelData
                    Layout.fillWidth: true
                    Label { text: textRow.modelData[1]; Layout.fillWidth: true }
                    TextField { text: inspector.values[textRow.modelData[0]] || ""; onEditingFinished: if (textRow.modelData[0] === "family" || /^#[0-9a-f]{6}$/i.test(text)) inspector.setValue(textRow.modelData[0],text) }
                }
            }
        }
    }
}
