import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "glyphs.js" as Glyphs

ColumnLayout {
    id:dock
    signal applyMotion(string preset)
    signal requestPreviews()
    property bool active:false
    property bool networkEnabled:false
    property int previewGeneration:0
    readonly property var symbols:assetBackend?JSON.parse(assetBackend.symbolNames()):[]
    function resetPreviews(){
        previewGeneration++
        if(assetBackend&&typeof assetBackend.resetSymbolPreviews==="function")assetBackend.resetSymbolPreviews()
    }
    onActiveChanged:if(!active)resetPreviews()
    spacing:6
    palette.windowText:panelTheme.fg_bright;palette.text:panelTheme.fg_bright;palette.buttonText:panelTheme.fg_bright;palette.base:panelTheme.input
    Label {text:"Google assets";font.bold:true;font.pixelSize:14}
    TextField {
        id:search;objectName:"iconSearch";Layout.fillWidth:true;leftPadding:28
        placeholderText:"Search Material Symbols"
        onTextChanged:{if(text.trim())dock.requestPreviews();if(dock.active)dock.resetPreviews()}
        VectorGlyph {objectName:"assetSearchIcon";anchors.left:parent.left;anchors.leftMargin:8;anchors.verticalCenter:parent.verticalCenter;width:14;height:14;pathData:Glyphs.symbols.search;ink:panelTheme.fg_dim;weight:1.8}
    }
    GridView {
        id:results;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
        model:{
            const source=dock.symbols
            const clean=s=>s.toLowerCase().replace(/[-_]+/g," ").trim()
            const term=clean(search.text), tokens=term.split(/\s+/)
            if(!term)return source
            const pool=source.filter(n=>tokens.every(w=>clean(n).includes(w)))
            return pool.sort((a,b)=>{
                const rank=n=>clean(n)===term?0:clean(n).startsWith(term)?1:2
                return rank(a)-rank(b)||a.localeCompare(b)
            })
        }
        ScrollBar.vertical:ScrollBar{}
        cellWidth:width/Math.max(1,Math.floor(width/94));cellHeight:94
        delegate:Item {
            id:symbolTile
            objectName:"symbol-tile-"+modelData
            required property string modelData
            width:results.cellWidth;height:results.cellHeight
            property string geometry:assetBackend?assetBackend.geometry(modelData):""
            property bool requested:false
            property bool failed:false
            readonly property bool inViewport:symbolTile.y+symbolTile.height>results.contentY&&symbolTile.y<results.contentY+results.height
            onModelDataChanged:{geometry=assetBackend?assetBackend.geometry(modelData):"";requested=false;symbolTile.failed=false}
            Connections {target:dock;function onPreviewGenerationChanged(){symbolTile.requested=false}}
            Rectangle {
                anchors.fill:parent;anchors.margins:3;radius:8
                color:tileHover.hovered?panelTheme.hover:panelTheme.input
                border.color:tileHover.hovered?panelTheme.accent:panelTheme.border
            }
            VectorGlyph {
                anchors.horizontalCenter:parent.horizontalCenter;y:9;width:48;height:48
                ink:"#eee";filledPathData:assetBackend?assetBackend.filledPath(symbolTile.geometry):""
            }
            Label {
                anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom
                anchors.margins:8;height:25;horizontalAlignment:Text.AlignHCenter
                verticalAlignment:Text.AlignVCenter;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight
                text:symbolTile.modelData.replace(/_/g," ");font.pixelSize:10
            }
            HoverHandler {id:tileHover;cursorShape:symbolTile.geometry?Qt.OpenHandCursor:Qt.ArrowCursor}
            ToolTip.visible:tileHover.hovered
            ToolTip.delay:500
            ToolTip.text:symbolTile.modelData.replace(/_/g," ") + (symbolTile.failed ? " — unavailable" : "")
            Timer {
                interval:110
                running:dock.active&&dock.networkEnabled&&symbolTile.visible&&symbolTile.inViewport&&!symbolTile.geometry&&!symbolTile.requested
                onTriggered:{symbolTile.requested=true;assetBackend.previewSymbol(symbolTile.modelData)}
            }
            Connections {target:assetBackend;function onSymbolPreview(name,geo){if(dock.active&&name===symbolTile.modelData){symbolTile.geometry=geo;symbolTile.failed=!geo}}}
            DragHandler {
                id:grab;enabled:!!symbolTile.geometry;target:null
                onActiveChanged:if(active)ghost.Drag.active=true;else if(ghost.Drag.active){ghost.Drag.drop();ghost.Drag.active=false}
            }
            Item {
                id:ghost;width:24;height:24;x:grab.centroid.position.x-12;y:grab.centroid.position.y-12
                Drag.keys:["library-icon"];Drag.hotSpot.x:12;Drag.hotSpot.y:12
                readonly property string assetName:symbolTile.modelData
                readonly property string assetGeometry:symbolTile.geometry
            }
        }
    }
    Label {text:"Animation presets";font.bold:true}
    Flow {
        Layout.fillWidth:true;spacing:3
        Repeater {
            model:[["Fade in","fade"],["Slide up","slide"],["Pulse","pulse"]]
            delegate:StudioButton {
                id:preset
                required property var modelData
                text:modelData[0];hint:"Apply to the selected object, or drag onto an object"
                onClicked:dock.applyMotion(modelData[1])
                DragHandler {
                    id:motionGrab;target:null
                    onActiveChanged:if(active){motionGhost.Drag.active=true}else if(motionGhost.Drag.active){motionGhost.Drag.drop();motionGhost.Drag.active=false}
                }
                Item {
                    id:motionGhost
                    x:motionGrab.centroid.position.x;y:motionGrab.centroid.position.y;width:1;height:1
                    Drag.keys:["motion-preset"]
                    readonly property string presetName:preset.modelData[1]
                }
            }
        }
    }
    Label {text:"Presets play in HTML export.";font.pixelSize:10}
}
