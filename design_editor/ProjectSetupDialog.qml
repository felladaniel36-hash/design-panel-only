// Project setup dialog: pick a tech stack, see the approval gate, then create.
// Extracted from Panel.qml. The objectName "setupDialog" and the
// `setup` alias in Panel.qml are a contract for the offscreen smoke test.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "catalog.js" as Catalog
import "glyphs.js" as Glyphs

Dialog {
    id: root
    // The owning Panel window: the only upward dependency. Its project
    // properties (projectName, projectStack, staticNoJs, layoutMode) are
    // written on Create.
    required property var panel
    objectName: "setupDialog"
    anchors.centerIn: parent
    width: Math.min(640, panel.width - 24)
    height: Math.min(640, panel.height - 16)
    title: "Create a project"
    modal: true
    closePolicy: Popup.NoAutoClose
    onOpened: nameField.forceActiveFocus()
    property var selected: []
    function toggle(name) {
        selected = selected.includes(name) ? selected.filter(function(item) { return item !== name }) : selected.concat([name])
        root.refreshApproval()
    }
    readonly property var stacks: Catalog.entries
    function categoryFor(stack) {
        return platform.currentIndex === 2 && stack.length > 6 ? stack[6] : stack[3]
    }
    // ---- Approval gate -------------------------------------------------
    // ``stackApproval`` is the Qt bridge over ``stack_registry.resolve_stack``.
    // Create stays disabled until the name is set *and* the selection is
    // approved, so an unmapped/native-only stack can never be exported as a
    // silent plain-HTML project.
    property string approvalJson: "{}"
    property var approval: ({})
    property bool staticNoJs: false
    function refreshApproval() {
        approvalJson = stackApproval.resolve(root.selected.join(" + "), layoutChoice.currentText, staticNoJs)
        approval = JSON.parse(approvalJson)
    }
    function tierLabel(tier) {
        return tier === "full" ? "Full export" : tier === "baseline" ? "Baseline export" : "Handoff only"
    }
    // Adds the default technology for each missing role in one step, so the
    // selection is approved without the user hunting for the right layer.
    function fillMissingDefaults() {
        const defaults = { structure: "HTML", style: "CSS", runtime: "JavaScript" }
        let next = selected.slice()
        for (const role of (approval.missing_roles || [])) {
            const tech = defaults[role]
            if (tech && !next.includes(tech)) next.push(tech)
        }
        selected = next
        refreshApproval()
    }
    function missingRoleLabel(role) {
        return role === "structure" ? "page structure" : role === "style" ? "styling" : "runtime logic"
    }
    onVisibleChanged: if (visible) refreshApproval()
    contentItem: ScrollView {
        id: setupScroll
        clip: true
        ColumnLayout {
            width: setupScroll.availableWidth
            spacing: 6
        Label { text: "Project name" }
        TextField { id: nameField; Layout.fillWidth: true; placeholderText: "e.g. My portfolio"; Accessible.name: "Project name" }
        Label { text: "Project layout" }
        ComboBox {
            id: layoutChoice
            Layout.fillWidth: true
            model: ["Web app", "Mobile app"]
            Accessible.name: "Project layout"
            onActivated: platform.currentIndex = currentIndex + 1
        }
        ComboBox {
            id: platform
            currentIndex: 1
            Layout.fillWidth: true
            model: ["Web & mobile apps", "Web apps", "Mobile apps"]
            Accessible.name: "Filter technologies by platform"
            onActivated: if (currentIndex > 0) layoutChoice.currentIndex = currentIndex - 1
        }
        TextField {
            id: search
            Layout.fillWidth: true
            placeholderText: "Search technologies…"
            Accessible.name: "Search frontend technologies"
        }
        ListView {
            id: results
            objectName: "technologyList"
            Layout.fillWidth: true
            Layout.preferredHeight: 220
            Layout.minimumHeight: 160
            clip: true
            model: root.stacks.filter(function(stack) {
                return (platform.currentIndex === 0 || stack[4].includes(platform.currentText))
                    && [stack[0], stack[4], root.categoryFor(stack)].join(" ").toLowerCase().includes(search.text.trim().toLowerCase())
            })
            ScrollBar.vertical: ScrollBar {}
            delegate: CheckDelegate {
                required property var modelData
                width: results.width
                height: 36
                checked: root.selected.includes(modelData[0])
                onClicked: root.toggle(modelData[0])
                Accessible.name: modelData[0]
                contentItem: RowLayout {
                    Rectangle {
                        Layout.preferredWidth: 25
                        Layout.preferredHeight: 25
                        radius: 5
                        color: modelData[2]
                        Text { anchors.centerIn: parent; text: modelData[1]; color: "white"; font.bold: true }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.rightMargin: 30
                        spacing: 0
                        Label { Layout.fillWidth: true; text: modelData[0]; elide: Text.ElideRight }
                    }
                }
            }
            Label { anchors.centerIn: parent; visible: results.count === 0; text: "No matching technologies" }
        }
        Label { text: "Selected tech stack (" + root.selected.length + ")"; font.bold: true }
        Label { visible: root.selected.length === 0; text: "No technologies selected yet" }
        RowLayout {
            Layout.fillWidth: true
            visible: root.selected.length > 0
            Label { text: "Capability:"; font.bold: true }
            Rectangle {
                Layout.preferredWidth: 10
                Layout.preferredHeight: 10
                radius: 5
                color: root.approval.tier === "full" ? "#a9bda6" : root.approval.tier === "baseline" ? "#c4b598" : "#d39b9e"
            }
            Label {
                Layout.fillWidth: true
                text: root.tierLabel(root.approval.tier || "handoff_only")
                color: root.approval.tier === "full" ? "#a9bda6" : root.approval.tier === "baseline" ? "#c4b598" : "#d39b9e"
            }
        }
        Button {
            objectName: "fillMissingDefaultsButton"
            visible: (root.approval.missing_roles || []).length > 0
            text: "Fill missing defaults"
            onClicked: root.fillMissingDefaults()
        }
        Flow {
            Layout.fillWidth: true
            visible: (root.approval.missing_roles || []).length > 0
            spacing: 4
            Repeater {
                model: root.approval.missing_roles || []
                delegate: Rectangle {
                    width: root.missingRoleLabel(modelData).length * 7 + 12
                    height: 20
                    radius: 10
                    color: "#2a2a2e"
                    Label {
                        anchors.centerIn: parent
                        text: "Missing " + root.missingRoleLabel(modelData)
                        color: "#c4b598"
                        font.pixelSize: 11
                    }
                }
            }
        }
        Label {
            Layout.fillWidth: true
            visible: (root.approval.warnings || []).length > 0
            wrapMode: Text.WordWrap
            color: "#c4b598"
            text: (root.approval.warnings || []).join("\n")
        }
        CheckBox {
            Layout.fillWidth: true
            visible: root.selected.length > 0
            text: "Static / no-JS export"
            checked: root.staticNoJs
            onToggled: { root.staticNoJs = checked; root.refreshApproval() }
        }
        Label {
            Layout.fillWidth: true
            visible: root.staticNoJs
            wrapMode: Text.WordWrap
            color: "#b2b1b8"
            font.pixelSize: 11
            text: "Exports semantic HTML only — no interactions or runtime. Capability drops to baseline."
        }
        ListView {
            id: selectedList
            visible: root.selected.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(72, count * 36)
            clip: true
            model: root.selected
            ScrollBar.vertical: ScrollBar {}
            delegate: RowLayout {
                required property string modelData
                width: selectedList.width - 12
                height: 36
                Label { Layout.fillWidth: true; text: modelData; elide: Text.ElideRight }
                ToolButton {
                    contentItem: VectorGlyph {implicitWidth:16;implicitHeight:16;pathData:Glyphs.symbols.close;ink:panelTheme.fg;weight:1.9}
                    Accessible.name: "Remove " + modelData
                    onClicked: root.toggle(modelData)
                }
            }
        }
        }
    }
    footer: DialogButtonBox {
        Button { text: "Open project"; onClicked: projectOpen.open() }
        Button {
            text: "Create project"
            enabled: nameField.text.trim().length > 0 && root.selected.length > 0
                     && root.approval.approved === true
            onClicked: {
                panel.layoutMode = layoutChoice.currentText
                panel.projectName = nameField.text.trim()
                panel.projectStack = root.selected.join(" + ")
                panel.staticNoJs = root.staticNoJs
                panel.title = panel.panelName + " — " + panel.projectName + " — " + panel.projectStack
                root.close()
            }
        }
    }
}
