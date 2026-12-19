// Main editor menu bar (File, Edit, View, Layout, Object, Window, Help).
// Extracted from Panel.qml. Dialog ids are passed in as required properties
// so the menu items can still open them; the instance keeps `mainMenu`.
import QtQuick
import QtQuick.Controls

MenuBar {
    id: root
    objectName: "editorMenuBar"
    required property var panel
    required property var setup
    required property var projectOpen
    required property var projectSave
    required property var sourceFolderDialog
    required property var handoffExport
    background:Rectangle {color:panelTheme.panel;border.color:panelTheme.border}
    Menu { title:"File"
        MenuItem {text:"New project…";onTriggered:setup.open()}
        MenuItem {text:"Open project…";onTriggered:projectOpen.open()}
        MenuItem {text:"Save project…";onTriggered:projectSave.open()}
        MenuItem {text:"Export source code in project stack…";onTriggered:sourceFolderDialog.open()}
        MenuItem {text:"Export developer handoff…";onTriggered:handoffExport.open()}
    }
    Menu { title:"Edit"
        MenuItem {text:"Undo  Ctrl+Z";enabled:panel.past.length>0;onTriggered:panel.undo()}
        MenuItem {text:"Redo";enabled:panel.future.length>0;onTriggered:panel.redo()}
        MenuSeparator {}
        MenuItem {text:"Copy";enabled:panel.selectionRoots().length>0;onTriggered:panel.copyObjects()}
        MenuItem {text:"Paste";enabled:!!objectClipboard&&objectClipboard.hasLayers;onTriggered:panel.pasteObjects()}
        MenuItem {text:"Duplicate  Ctrl+D";enabled:panel.selectionRoots().length>0;onTriggered:panel.duplicateObjects()}
        MenuSeparator {}
        MenuItem {text:"Delete";enabled:panel.selectedShape>=0;onTriggered:panel.erase()}
    }
    Menu { title:"View"
        MenuItem {text:"Fit artboard";onTriggered:panel.zoomToBox({sx:0,sy:0,sw:1,sh:1},false)}
        MenuItem {text:"Fit width";onTriggered:panel.zoomToBox({sx:0,sy:0,sw:1,sh:1},true)}
        MenuItem {text:"Fit selection";enabled:panel.selectedIndices().length>0;onTriggered:panel.zoomToSelection()}
        MenuItem {text:"Page background";checkable:true;checked:panel.showPaper;onToggled:panel.showPaper=checked}
        MenuItem {text:"Column guides";checkable:true;checked:panel.showColumns;onToggled:panel.showColumns=checked}
        MenuItem {text:"Baseline guides";checkable:true;checked:panel.showBaseline;onToggled:panel.showBaseline=checked}
        MenuItem {text:"Wireframe mode";checkable:true;checked:panel.wireframeMode;onToggled:panel.wireframeMode=checked}
    }
    Menu { title:"Layout"
        MenuItem {text:"Design view";onTriggered:panel.responsivePreview=false}
        Menu { title:"Responsive preview"
            MenuItem {text:"Desktop · 1440 px";onTriggered:{panel.previewWidth=1440;panel.responsivePreview=true}}
            MenuItem {text:"Tablet · 768 px";onTriggered:{panel.previewWidth=768;panel.responsivePreview=true}}
            MenuItem {text:"Phone · 375 px";onTriggered:{panel.previewWidth=375;panel.responsivePreview=true}}
            MenuItem {text:"Phone · 390 px";onTriggered:{panel.previewWidth=390;panel.responsivePreview=true}}
        }
        MenuItem {text:"Snap to grid";checkable:true;checked:panel.snapEnabled;onToggled:panel.snapEnabled=checked}
        MenuItem {text:"Object alignment guides";checkable:true;checked:panel.objectGuides;onToggled:panel.objectGuides=checked}
        Menu {title:"Align and distribute"
            MenuItem{text:"Align left";onTriggered:panel.arrangeSelection("left")}
            MenuItem{text:"Center horizontally";onTriggered:panel.arrangeSelection("center")}
            MenuItem{text:"Align right";onTriggered:panel.arrangeSelection("right")}
            MenuItem{text:"Align top";onTriggered:panel.arrangeSelection("top")}
            MenuItem{text:"Center vertically";onTriggered:panel.arrangeSelection("middle")}
            MenuItem{text:"Align bottom";onTriggered:panel.arrangeSelection("bottom")}
            MenuSeparator{}
            MenuItem{text:"Equal horizontal gaps";onTriggered:panel.arrangeSelection("gap-x")}
            MenuItem{text:"Equal vertical gaps";onTriggered:panel.arrangeSelection("gap-y")}
        }
        MenuItem {text:"Snap rotation to 45° increments";checkable:true;checked:panel.snapRotation;onToggled:panel.snapRotation=checked}
    }
    Menu { title:"Object"
        MenuItem {text:"Properties…";enabled:panel.selectedShape>=0;onTriggered:panel.openInspector()}
        MenuItem {text:"Convert to curves  Ctrl+Q";enabled:panel.selectedShape>=0;onTriggered:panel.convertSelection()}
        MenuItem {text:"Bring to front";enabled:panel.selectedShape>=0;onTriggered:panel.orderSelection("front")}
        MenuItem {text:"Send to back";enabled:panel.selectedShape>=0;onTriggered:panel.orderSelection("back")}
    }
    Menu {title:"Window"
        MenuItem{text:"Inspector dock";checkable:true;checked:panel.dockOpen;onToggled:panel.dockOpen=checked}
    }
    Menu {title:"Help";MenuItem{text:"Tool hints";onTriggered:{panel.dockOpen=true;panel.dockTab=0}}}
}
