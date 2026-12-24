import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Shapes as VS
import "canvas.js" as Drawing
import "tools.js" as Tools
import "panel_helpers.js" as PanelHelpers
import "gestures.js" as Gesture
import "vector.js" as Vector
import "catalog.js" as Catalog
import "glyphs.js" as Glyphs
import "templates.js" as Templates
import "toolrail_pager.js" as Pager
import "footprint.js" as Footprint
import "segment_cache.js" as SegmentCache
import "angle_snap.js" as AngleSnap
import "crop_bounds.js" as CropBounds

Window {
    id: panel
    width: 1280
    height: 800
    minimumWidth: 920
    minimumHeight: 320
    visible: false
    readonly property string panelName: "Design"
    title: panelName
    flags: Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint | Qt.WindowCloseButtonHint | Qt.WindowMinimizeButtonHint
    color: panelTheme.editor
    // The root palette also reaches stock dialogs, combos and popups, so they
    // match the editor theme.
    palette.window: panelTheme.panel; palette.windowText: panelTheme.fg_bright
    palette.base: panelTheme.input; palette.alternateBase: panelTheme.hover
    palette.text: panelTheme.fg_bright; palette.button: panelTheme.button; palette.buttonText: panelTheme.fg_bright
    palette.highlight: panelTheme.accent; palette.highlightedText: panelTheme.editor
    palette.toolTipBase: panelTheme.hover; palette.toolTipText: panelTheme.fg_bright
    palette.placeholderText: panelTheme.fg_faint
    palette.light: panelTheme.border; palette.mid: panelTheme.border_soft; palette.dark: panelTheme.editor

    property bool isClosing: false
    property bool finishedEmitted: false
    property string projectPath: ""
    property string projectDirectory: ""
    property int projectLoadSerial: 0
    signal finished()
    function reveal() { visible = true; requestActivate() }
    onClosing: (close) => {
        isClosing = true
        livePreviewTimer.stop()
        if(typeof livePreview !== "undefined" && livePreview) livePreview.shutdown()
        if (!finishedEmitted) { finishedEmitted = true; finished() }
    }

    function openProjectPath(path) {
        if (!path) return
        const source=Qt.resolvedUrl(path)
        exportMessage = openProjectDoc(designExporter.openProject(source),source)
    }
    onProjectLoadSerialChanged: if (projectPath) Qt.callLater(function() { openProjectPath(projectPath) })

    property int extendedHeight: 0
    property int framePreset:0
    property int previewWidth:390
    readonly property int frameWidth:framePreset||(layoutMode==="Mobile app"?390:1440)
    function foldHeight(width){return width===768?1024:width===375?812:width===390?844:810}
    readonly property int deviceHeight:foldHeight(frameWidth)
    function setFramePreset(width){
        const before=snapshot()
        framePreset=width;resetView();record(before)
    }
    readonly property int contentHeightPx: Math.max(deviceHeight,extendedHeight)
    property real guideX: -1
    property real guideY: -1
    function setContentHeight(value, deferUndo) {
        const next=Math.max(deviceHeight,Math.min(4000,value));if(next===contentHeightPx)return
        const before=snapshot(),ratio=contentHeightPx/next
        for(let i=0;i<shapes.count;i++) {const o=shapes.get(i);shapes.set(i,{sy:o.sy*ratio,sh:o.sh*ratio})}
        extendedHeight=next;pickRevision++;if(!deferUndo)record(before)
    }
    function alignmentTargets(exclude) {
        let x=[0,.5,1],y=[0,deviceHeight/contentHeightPx,1]
        for(let i=0;i<shapes.count;i++) {
            if(exclude.includes(i))continue
            const o=shapes.get(i);if(o.hidden||o.kind==="Group"||o.angle||o.skew||o.skewY)continue
            x.push(o.sx,o.sx+o.sw/2,o.sx+o.sw);y.push(o.sy,o.sy+o.sh/2,o.sy+o.sh)
        }
        return {x:x,y:y}
    }
    property bool snapRotation: true
    property int rotationSnapAngle: -1
    property bool showColumns: true
    property bool showBaseline: false
    property bool wireframeMode: false
    property bool showPaper: true
    property int dockTab: 3
    property bool dockOpen: true
    property bool assetPreviewsEnabled: true
    readonly property var swatches: ["none","#141414","#282828","#404040","#575757","#707070","#898989","#a3a3a3","#bdbdbd","#d7d7d7","#f0f0f0","#ffffff","#151eff","#2583ff","#09bfe8","#21a62f","#66c93e","#ffe400","#ff9c13","#ef3026","#eb1678","#a130be","#673ab7","#303860","#31666e","#117966","#75c9aa","#c3deb0","#f0e2c1","#9a6a54"]
    function applySwatch(value, outline) {
        if(responsivePreview)return
        const indices=selectedIndices(), before=snapshot()
        for(const i of indices) {
            const o=shapes.get(i)
            if(outline) {
                if(o.kind==="Text") {
                    if(value==="none")shapes.setProperty(i,"textStroke",0)
                    else shapes.set(i,{outline:value,textStroke:o.textStroke||1})
                    fitPointText(i);continue
                }
                if(o.kind!=="Text" && o.kind!=="Design Section") {
                    if(o.kind==="Icon" && value!=="none"){shapes.set(i,{tint:value,stroke:o.stroke||2});continue}
                    if(value==="none")shapes.setProperty(i,"stroke",0)
                    else shapes.set(i,{outline:value,stroke:o.stroke||1})
                }
            } else if(value==="none") {
                if(o.kind!=="Text"&&o.kind!=="Icon")shapes.setProperty(i,"fill","None")
            } else if(o.kind==="Text"||o.kind==="Icon")shapes.setProperty(i,"tint",value)
            else shapes.set(i,{tint:value,fill:"Solid"})
        }
        record(before)
    }
    property bool templatesOpen:false
    function addTemplate(key,px,py) {
        if(responsivePreview)return
        const entry=Templates.catalog.find(function(t){return t[1]===key});if(!entry)return
        const g=gridSpec,left=g.x[0]*g.w,right=g.x[g.x.length-1]*g.w,inner=right-left
        const w=entry[0]==="Buttons"?(key==="button-full"?inner:Math.min(inner,280)):entry[0]==="Sidebar"?Math.min(["floating-sidebar","hover-rail"].includes(key)?240:key==="mini-rail"?248:["tree","drilldown"].includes(key)?260:["facets","offcanvas"].includes(key)?280:key==="toc"?220:key==="dual-rail"?284:256,inner):key==="pill"?Math.min(536,inner):inner
        const layout=Templates.materialize(key,w,frameWidth<600)
        if(!layout.nodes.length)return
        const before=snapshot(), padTop=g.y[0]*g.h
        let x=px<0?(key==="pill"?(g.w-w)/2:key==="toc"?right-w:left):(key==="pill"?px*g.w-w/2:px*g.w), y=py<0?padTop:py*g.h
        if(py<0&&key!=="toc")for(let i=0;i<shapes.count;i++){const o=shapes.get(i);if(!o.hidden&&o.kind!=="Group"&&!o.parentUid)y=Math.max(y,(o.sy+o.sh)*g.h+24)}
        if(snapEnabled){if(key!=="pill"&&!(key==="toc"&&px<0))x=Drawing.nearest(x/g.w,g.x)*g.w;y=Math.round(y/4)*4}
        x=Drawing.clamp(x,left,right-(entry[0]==="Buttons"?layout.nodes[0].w:w));y=Math.max(padTop,y)
        if(layout.height+padTop*2>4000){exportMessage="This template is too tall for the current artboard limit";return}
        y=Math.min(y,4000-layout.height-padTop)
        if(y+layout.height+padTop>contentHeightPx)setContentHeight(Math.ceil((y+layout.height+padTop)/4)*4,true)
        const ids=layout.nodes.map(function(){return "node-"+(++serial)})
        layout.nodes.forEach(function(n,i){
            const o=Object.assign({},n,{uid:ids[i],label:i===0?entry[2]:(n.caption||n.semantic),groupUid:"",
                parentUid:n.parent<0?"":ids[n.parent],templateNode:true,templateUid:ids[0],sx:(x+n.x)/g.w,sy:(y+n.y)/contentHeightPx,sw:n.w/g.w,sh:n.h/contentHeightPx})
            delete o.x;delete o.y;delete o.w;delete o.h;delete o.parent
            if(n.handoff){o.handoff=Object.assign({},n.handoff);o.handoffJson=JSON.stringify(n.handoff)}
            // Keep the browser control's semantics on its text layer, not on its painted surface.
            if(n.kind==="Text"&&(o.uiFill||String(o.uiType).startsWith("kit-")&&o.stroke>0)) {
                shapes.append(Tools.copy({uid:"node-"+(++serial),label:(n.caption||entry[2])+" background",kind:"Rectangle",caption:"",padding:0,
                    companionUid:o.uid,uiType:"template-background",templateNode:true,templateUid:ids[0],parentUid:o.parentUid,sx:o.sx,sy:o.sy,sw:o.sw,sh:o.sh,
                    tint:o.uiFill||"#ffffff",fill:o.uiFill?"Solid":"None",stroke:o.stroke||0,outline:o.outline||"#64748b",corner:o.corner||0,
                    shadow:o.uiType==="kit-elevated"?3:0}));
                o.uiFill="";o.stroke=0
            }
            const spec=n.kind==="Text"?Templates.iconSpec(n):null
            let icon=null
            if(spec&&spec.name&&assetBackend){
                const geometry=assetBackend.geometry(spec.name)
                if(geometry){
                    const size=Math.min(20,n.h*.62,n.w*.72), left=spec.side==="center"?(n.w-size)/2:spec.side==="end"?Math.max(0,n.w-size-6):6
                    o.caption=spec.caption;o.iconSide=spec.side;o.iconInset=spec.side==="center"?0:size+10
                    if(spec.clearMeta)o.uiLabel=""
                    if(spec.label)o.uiLabel=spec.label
                    icon=Tools.copy({uid:"node-"+(++serial),label:"Material Symbol · "+spec.name,kind:"Icon",caption:"",padding:0,assetName:spec.name,assetSvg:geometry,assetProvider:"google-material",
                        companionUid:o.uid,uiType:"template-icon",templateNode:true,templateUid:ids[0],parentUid:o.parentUid,sx:o.sx+left/g.w,sy:o.sy+(n.h-size)/2/contentHeightPx,
                        sw:size/g.w,sh:size/contentHeightPx,tint:o.tint,stroke:2})
                }
            }
            shapes.append(Tools.copy(o));if(icon)shapes.append(icon)
        })
        tool="Select";selectedShape=layerIndex(ids[0]);selection=[selectedShape];record(before)
        exportMessage=entry[2]+" added"
    }
    function addIcon(name, geometry, px, py) {
        if(responsivePreview)return
        const before=snapshot(), g=gridSpec, w=48/g.w,h=48/g.h
        const x=px<0?.5:px, y=py<0?g.y[0]+24/g.h:py
        const sx=Math.max(g.x[0],Math.min(g.x[g.x.length-1]-w,x-w/2))
        const sy=Math.max(g.y[0],Math.min(g.y[g.y.length-1]-h,y-h/2))
        shapes.append(Tools.copy({uid:"node-"+(++serial),kind:"Icon",label:name,sx:sx,sy:sy,sw:w,sh:h,
            assetSvg:geometry,assetName:name,assetProvider:"google-material",tint:"#161616",stroke:2,caption:"",padding:0}))
        tool="Select";selectedShape=shapes.count-1;selection=[selectedShape];record(before)
    }
    function applyMotionPreset(name,index) {
        if(responsivePreview)return
        if(index<0||index>=shapes.count){exportMessage="Select an object before applying motion";return}
        if(shapes.get(index).locked)return
        const before=snapshot();shapes.set(index,{motionPreset:name,duration:600});record(before)
        if(index===selectedShape)syncBehaviour()
        exportMessage="Animation applied · preview in exported HTML"
    }
    function panelHintText() {
        if (panel.dockTab === 0 && panel.tool === "Select")
            return "Click to select. Shift-click to add objects to the selection. Click again to switch between resize and rotation handles."
        if (panel.dockTab === 0 && panel.tool === "Shape")
            return "Drag nodes or segments to edit the contour. Double-click a segment to insert a node."
        if (panel.dockTab === 0) return "Active tool: " + panel.tool
        if (panel.selectedShape >= 0) { const o = shapes.get(panel.selectedShape); return o.label || o.kind }
        return "Select an object to edit its properties."
    }
    function openInspector() {
        if (selectedShape<0)return
        inspector.values=Tools.copy(shapes.get(selectedShape));inspector.open()
    }
    function nudge(dx,dy,objectsOnly) {
        const indices=selectedIndices()
        if(!indices.length || responsivePreview){if(!objectsOnly){panX+=dx*10;panY+=dy*10}return}
        const before=snapshot()
        for(const i of indices){const o=shapes.get(i);shapes.set(i,{sx:o.sx+dx/gridSpec.w,sy:o.sy+dy/gridSpec.h})}
        pickPivot=null;pickRevision++;record(before)
    }
    function trackedPosition(axis){
        if(selectedShape<0||selectedShape>=shapes.count)return 0
        const o=shapes.get(selectedShape), key=axis==="x"?"sx":"sy", scale=axis==="x"?gridSpec.w:gridSpec.h
        if(o.kind!=="Group")return o[key]*scale
        const members=selectedIndices()
        return members.length?Math.min(...members.map(i=>shapes.get(i)[key]))*scale:0
    }
    function placeSelection(axis,value){
        if(responsivePreview||!Number.isFinite(value)||!selectedIndices().length)return
        const delta=value-trackedPosition(axis)
        if(Math.abs(delta)>1e-8)nudge(axis==="x"?delta:0,axis==="y"?delta:0,true)
    }
    readonly property bool canNudgeObjects: {
        if(!objectCommands||!selectedIndices().length||panel.activeFocusItem instanceof ComboBox||panel.activeFocusItem instanceof SpinBox||panel.activeFocusItem instanceof TextField||
            setup.visible||labelDialog.visible||pageDialog.visible||pageRenameDialog.visible||heightDialog.visible||rotationDialog.visible||inspector.visible||layerSettings.visible||pickOrderMenu.visible)return false
        for(let i=0;i<mainMenu.count;i++)if(mainMenu.menuAt(i).visible)return false
        return true
    }
    Shortcut {sequence:"Left";enabled:panel.canNudgeObjects;onActivated:panel.nudge(-1,0,true)}
    Shortcut {sequence:"Right";enabled:panel.canNudgeObjects;onActivated:panel.nudge(1,0,true)}
    Shortcut {sequence:"Up";enabled:panel.canNudgeObjects;onActivated:panel.nudge(0,-1,true)}
    Shortcut {sequence:"Down";enabled:panel.canNudgeObjects;onActivated:panel.nudge(0,1,true)}
    Shortcut {sequence:"Shift+Left";enabled:panel.canNudgeObjects;onActivated:panel.nudge(-10,0,true)}
    Shortcut {sequence:"Shift+Right";enabled:panel.canNudgeObjects;onActivated:panel.nudge(10,0,true)}
    Shortcut {sequence:"Shift+Up";enabled:panel.canNudgeObjects;onActivated:panel.nudge(0,-10,true)}
    Shortcut {sequence:"Shift+Down";enabled:panel.canNudgeObjects;onActivated:panel.nudge(0,10,true)}
    property bool responsivePreview: false
    property string exportMessage: ""
    property var past: []
    property var future: []
    property int serial: 0
    property var pages:[{id:"page-1",name:"Page 1",nodes:[],height:0,past:[],future:[]}]
    property var projectAssets:[]
    property int projectGeneration:1
    property int activePage:0
    property int pageSerial:1
    function nodes() {
        let result = []
        for (let i=0;i<shapes.count;i++) result.push(Tools.copy(shapes.get(i)))
        return result
    }
    function allPages(){
        return pages.map((p,i)=>i===activePage?Object.assign({},p,{nodes:nodes(),height:extendedHeight,width:framePreset,past:past,future:future}):p)
    }
    function savedPages(){
        return allPages().map(p=>({id:p.id,name:p.name,height:p.height,width:p.width||0,nodes:p.nodes.map(o=>{
            const n=Object.assign({},o), data=Tools.twins(o)
            n.event=data.event;n.behaviour=data.behaviour;n.handoff=data.handoff
            delete n.eventJson;delete n.behaviourJson;delete n.handoffJson;return n
        })}))
    }
    function collectAssets(){
        return PanelHelpers.collectAssets(projectAssets,allPages())
    }
    function projectPayload(){
        return {schema_version:2,
            project:{name:projectName,stack:projectStack,mode:layoutMode,height:extendedHeight,
                static_no_js:staticNoJs},
            pages:savedPages(),assets:collectAssets(),
            activePageId:pages[activePage].id,serial:serial,pageSerial:pageSerial}
    }
    function rememberProject(source){
        if(!source)return
        const raw=String(source)
        projectDirectory=raw.replace(/\/[^/]*$/,"")
    }
    function openProjectDoc(text,source){
        // A queued preview belongs to the outgoing project; drop it before the
        // scene swaps so it can never render or emit after the switch.
        livePreviewTimer.stop()
        if(typeof livePreview !== "undefined" && livePreview) livePreview.cancel()
        let out
        try{out=JSON.parse(text)}catch(e){return "Project open failed: unreadable response"}
        if(!out||typeof out!=="object")return "Project open failed: unreadable response"
        if(out.error)return "Project open failed ("+(out.errorType||"error")+"): "+out.error
        const doc=out.doc
        if(!doc||!Array.isArray(doc.pages)||!doc.pages.length||!doc.project)return "Project open failed: unreadable response"
        // Commit an active edit even when the current tool is already Select.
        resetFontAndEditStateForNewProject()
        tool="Select"
        pages=doc.pages;projectAssets=Array.isArray(doc.assets)?doc.assets:[]
        if(source)rememberProject(source);else projectDirectory=""
        activePage=Math.max(0,pages.findIndex(p=>p.id===doc.activePageId))
        pageSerial=Math.max(doc.pageSerial||1,...pages.map(p=>Number(p.id.split("-").pop())||0))
        restore(pages[activePage],false)
        projectName=doc.project.name;projectStack=doc.project.stack
        layoutMode=doc.project.mode;staticNoJs=!!doc.project.static_no_js
        title=panelName+" — "+doc.project.name
        serial=Math.max(doc.serial||0,...pages.map(p=>p.nodes.reduce((n,o)=>Math.max(n,Number(String(o.uid).match(/^node-(\d+)$/)?.[1])||0),0)))
        past=[];future=[];responsivePreview=false;resetView();syncBehaviour();setup.close()
        return out.warnings&&out.warnings.length?"Project opened with warnings: "+out.warnings.join("; "):"Project opened"
    }
    function switchPage(index){
        if(index<0||index>=pages.length||index===activePage)return
        if(editingTextUid)finishTextEdit(false)
        pages=allPages();resetSceneGeneration();activePage=index
        const page=pages[index]
        restore(page,false);past=page.past||[];future=page.future||[];resetView()
    }
    function addPage(name){
        const id="page-"+(++pageSerial)
        pages=pages.concat([{id:id,name:name.trim()||"Page "+pageSerial,nodes:[],height:0,past:[],future:[]}])
        switchPage(pages.length-1)
    }
    function renamePage(index,name){
        const trimmed=String(name||"").trim()
        if(index<0||index>=pages.length||trimmed==="")return
        const next=allPages()
        next[index]=Object.assign({},next[index],{name:trimmed})
        pages=next
    }
    // Live Action & Behaviour state: behaviourController mirrors the selection so
    // bound controls, badges and summaries update the moment a new item is picked.
    function syncBehaviour(){
        const node=selectedShape>=0?shapes.get(selectedShape):null
        if(behaviourController){
            behaviourController.load(node?JSON.stringify(node):"{}",JSON.stringify(allPages()))
            if(behaviourController.error)exportMessage="Interaction data error: "+behaviourController.error
        }
    }
    function commitBehaviour(key,value){
        if(selectedShape<0||shapes.get(selectedShape).locked)return
        if(!behaviourController||!behaviourController.set(key,String(value))){
            if(behaviourController&&behaviourController.error)exportMessage="Interaction data error: "+behaviourController.error
            return
        }
        const before=snapshot(), result=JSON.parse(behaviourController.commit(JSON.stringify(shapes.get(selectedShape))))
        if(result.error){exportMessage="Interaction data error: "+result.error;return}
        shapes.set(selectedShape,result)
        record(before);pickRevision++
    }
    function behaviourBadge(o){
        let parts=[]
        try{
            const beh=Tools.twin(o,"behaviour")
            if(beh.position==="sticky")parts.push("PIN "+(beh.edge==="bottom"?"bottom ":"top ")+(beh.inset||0)+"px")
            else if(beh.position==="fixed")parts.push("FIXED")
            if(beh.state&&beh.state!=="default")parts.push(String(beh.state).toUpperCase())
        }catch(e){return "Invalid behaviour: "+e.message}
        if(o.motionPreset)parts.push(o.motionPreset+" "+(o.duration||600)+"ms")
        return parts.join(" · ")
    }
    function openLabelDialog(){
        if(!selectionRoots().length)return
        syncBehaviour()
        const item=shapes.get(selectedShape)
        labelDialog.sourceUid=item.uid
        labelDialog.catalog=allPages()
        labelName.text=item.label||""
        actionTabs.currentIndex=0
        try{
            const data=Tools.twins(item)
            actionEditor.read(data.event);elementBehaviour.read(data.behaviour);handoffPanel.read(data.handoff)
        }catch(e){exportMessage="Interaction data error: "+e.message;return}
        labelDialog.open()
    }
    // event: {} when the item has no action. Saved format is unchanged, so existing projects open as before.
    function saveLabel(uid,name,event,behaviour,handoff){
        const index=layerIndex(uid)
        if(index<0||shapes.get(index).locked)return
        const before=snapshot()
        // Keep canonical dictionaries and their QML transport strings in sync.
        shapes.set(index,{label:name.trim(),event:event,eventJson:JSON.stringify(event),
            behaviour:behaviour,behaviourJson:JSON.stringify(behaviour),
            handoff:handoff,handoffJson:JSON.stringify(handoff),
            hidden:behaviourController?.visibility==="hidden",canvasHidden:behaviourController?.visibility==="canvas",
            motionPreset:behaviourController?.motionPreset||"",duration:behaviourController?.duration||0})
        record(before)
        syncBehaviour()
    }
    function snapshot() { return JSON.stringify({nodes:nodes(),height:extendedHeight,width:framePreset}) }
    function record(before) {
        if (before !== snapshot()) { past = past.concat([before]).slice(-80); future = [] }
    }
    property string editingTextUid:""
    property string textEditBefore:""
    property bool textSelectAll:false
    property var textCaretStart:null
    property var textCaretEnd:null
    property bool newTextSession:false
    TextMetrics {id:pointTextMetrics}
    FontMetrics {id:pointFontMetrics}
    property var pendingGoogleFonts: ({})
    function resetSceneGeneration(){
        projectGeneration++
        pendingGoogleFonts={}
        if(assetBackend&&typeof assetBackend.setFontGeneration==="function")assetBackend.setFontGeneration(projectGeneration)
    }
    function resetFontAndEditStateForNewProject(){
        if(editingTextUid)finishTextEdit(false)
        resetSceneGeneration()
    }
    function fontRequestKey(generation,uid,family,weight,italic){return [generation,uid,family,weight,italic].join(":")}
    function requestGoogleFontForNode(uid,family,styleSpec){
        const generation=projectGeneration, index=layerIndex(uid), spec=styleSpec||{}
        if(!uid||index<0||shapes.get(index).kind!=="Text"||shapes.get(index).locked||!family)return 0
        let weight=Number(spec.weight===undefined?400:spec.weight), italic=!!spec.italic
        if(!Number.isFinite(weight))weight=400
        const styles=assetBackend?JSON.parse(assetBackend.fontStyles(family)):[]
        if(styles.length){
            const closest=styles.sort((a,b)=>10000*(a[1]!==italic)-10000*(b[1]!==italic)+Math.abs(a[0]-weight)-Math.abs(b[0]-weight))[0]
            weight=closest[0];italic=closest[1]
        }
        const mode=spec.mode||"apply", next={}
        for(const key of Object.keys(pendingGoogleFonts)){
            const request=pendingGoogleFonts[key]
            if(!request||request.uid!==uid)next[key]=request
            else if(mode==="fit"&&request.mode==="apply"&&request.family!==family)next[key]=request
        }
        if(mode==="fit"&&Object.keys(next).some(key=>next[key]&&next[key].uid===uid&&next[key].mode==="apply"&&next[key].family!==family))return generation
        next[fontRequestKey(generation,uid,family,weight,italic)]={generation:generation,uid:uid,family:family,weight:weight,italic:italic,mode:mode}
        pendingGoogleFonts=next
        return generation
    }
    function ensureGoogleFont(o){
        if(o.kind!=="Text"||o.fontSource!=="google"||!assetBackend)return
        const weight=Math.round(o.weight===undefined?400:o.weight), italic=!!o.italic
        const generation=requestGoogleFontForNode(o.uid,o.family,{weight:weight,italic:italic,mode:"fit"})
        if(generation)assetBackend.fetchFontForGeneration(o.family,weight,italic,generation)
    }
    function chooseGoogleFont(family,weight,italic){
        const targets=selectedIndices().filter(i=>shapes.get(i).kind==="Text"&&!shapes.get(i).locked)
        if(!targets.length)return
        const first=shapes.get(targets[0])
        const style=JSON.parse(assetBackend.fontStyles(family)).sort((a,b)=>{
            const score=v=>10000*(v[1]!==first.italic)+Math.abs(v[0]-first.weight)
            return score(a)-score(b)
        })[0]
        if(!style)return
        const w=weight===undefined?style[0]:weight, it=italic===undefined?style[1]:italic
        let generation=0
        for(const i of targets)generation=requestGoogleFontForNode(shapes.get(i).uid,family,{weight:w,italic:it,mode:"apply"})||generation
        if(!generation)return
        exportMessage="Loading "+family+"…"
        assetBackend.fetchFontForGeneration(family,w,it,generation)
    }
    function applyGoogleFontResult(generation,uid,family,appliedFontFamily){
        if(generation!==projectGeneration||!uid||!family)return false
        const request=Object.values(pendingGoogleFonts).find(r=>r&&r.generation===generation&&r.uid===uid&&r.family===family)
        if(!request)return false
        const index=layerIndex(uid)
        if(index<0||shapes.get(index).kind!=="Text"||shapes.get(index).locked)return false
        const node=shapes.get(index)
        if(request.mode==="apply")shapes.set(index,{family:appliedFontFamily||family,fontSource:"google",weight:request.weight,italic:request.italic})
        else if(node.fontSource!=="google"||node.family!==family)return false
        fitPointText(index)
        return true
    }
    function fontRequestFinished(generation,family,weight,italic,error){
        if(generation!==projectGeneration)return
        const matches=Object.keys(pendingGoogleFonts).filter(key=>{
            const r=pendingGoogleFonts[key]
            return r&&r.generation===generation&&r.family===family&&r.weight===weight&&r.italic===italic
        })
        if(!matches.length)return
        const explicit=matches.some(key=>pendingGoogleFonts[key].mode==="apply"), before=snapshot(), next=Object.assign({},pendingGoogleFonts)
        let applied=false
        for(const key of matches){
            const request=next[key]
            delete next[key]
            if(!error&&applyGoogleFontResult(generation,request.uid,family,family))applied=true
        }
        pendingGoogleFonts=next
        if(applied&&explicit)record(before)
        if(explicit)exportMessage=error||(applied?family+" applied":"")
    }
    Connections {
        target:assetBackend
        function onFontRequestReady(generation,family,weight,italic,error){panel.fontRequestFinished(generation,family,weight,italic,error)}
    }
    // Preload once per project generation, not on a repeating 250 ms timer: a
    // polling timer re-fetches fonts/symbols for the whole session and races
    // project open/close. The generation counter is bumped on every project
    // load, so each project preloads exactly once when it becomes visible.
    property int assetPreloadGeneration: -1
    function preloadAssetsForGeneration(){
        if(!(typeof enableAssetPreload !== "undefined" && enableAssetPreload))return
        if(assetPreloadGeneration===projectGeneration)return
        assetPreloadGeneration=projectGeneration
        if(assetBackend&&typeof assetBackend.preload==="function")assetBackend.preload()
    }
    onVisibleChanged: preloadAssetsForGeneration()
    onProjectGenerationChanged: preloadAssetsForGeneration()

    // ---- Live preview --------------------------------------------------
    // One coalesced request per quiet period; the render goes through the same
    // page_document/_render_page path as a full export.
    property string livePreviewText: ""
    function requestLivePreview(){
        if(!(typeof livePreview !== "undefined" && livePreview))return
        const page=pages[activePage]
        if(!page)return
        const chosen=selectedIndices().map(function(i){return shapes.get(i)}).filter(Boolean)
        livePreview.request("panel", projectName, JSON.stringify({
            design:sourcePayload(),
            page:{id:page.id,name:page.name,width:page.width||framePreset,height:page.height,nodes:page.nodes},
            nodes:chosen.length?chosen:null
        }))
    }
    Connections {
        target: (typeof livePreview !== "undefined") ? livePreview : null
        function onSummaryReady(id, text){ if(id==="panel") panel.livePreviewText = text }
    }
    Timer { id:livePreviewTimer; interval:400; running:false; triggeredOnStart:false
        onTriggered:panel.requestLivePreview() }
    function fitPointText(index){
        if(index<0||index>=shapes.count)return
        const o=shapes.get(index);if(o.kind!=="Text"||!o.autoText)return
        pointTextMetrics.font=Qt.font({family:o.family,pixelSize:Math.max(1,o.fontSize),weight:o.weight,italic:o.italic,letterSpacing:o.textTracking})
        pointFontMetrics.font=pointTextMetrics.font
        const lines=String(o.caption||"").split("\n"), inset=2*o.padding+o.textStroke, spacing=pointFontMetrics.lineSpacing*o.leading/100
        let w=8
        for(const line of lines){pointTextMetrics.text=line;w=Math.max(w,pointTextMetrics.advanceWidth,pointTextMetrics.boundingRect.x+pointTextMetrics.boundingRect.width)}
        shapes.set(index,{sw:Math.ceil(w+inset+3)/gridSpec.w,sh:Math.ceil(Math.max(pointFontMetrics.height,spacing)+(lines.length-1)*spacing+inset+2)/contentHeightPx})
        pickRevision++
    }
    function fitVectorBox(index){
        if(index<0||index>=shapes.count)return
        const patch=Vector.fitBox(Tools.copy(shapes.get(index)))
        if(patch){shapes.set(index,patch);pickRevision++}
    }
    function change(index, key, value) {
        const before = snapshot(); shapes.setProperty(index,key,value)
        if(key==="family")shapes.setProperty(index,"fontSource","")
        if(key==="vector")fitVectorBox(index)
        if(["caption","fontSize","family","weight","leading","padding","textStroke","autoText","italic","textTracking"].includes(key))fitPointText(index)
        record(before)
        if(key==="weight"||key==="italic")ensureGoogleFont(shapes.get(index))
        if(index===selectedShape)syncBehaviour()
    }
    function beginTextEdit(index,all,from,to,creationBefore){
        const o=index>=0&&index<shapes.count?shapes.get(index):null
        if(!o||o.kind!=="Text"||o.locked||o.hidden)return
        if(editingTextUid)finishTextEdit(false)
        selection=[index];selectedShape=index;pointer.transformMode=false
        textEditBefore=creationBefore||snapshot();newTextSession=!!creationBefore;textSelectAll=all;textCaretStart=from||null;textCaretEnd=to||null;editingTextUid=o.uid
    }
    function previewTextEdit(uid,content){
        if(editingTextUid!==uid)return
        const i=layerIndex(uid);if(i<0||shapes.get(i).caption===content)return
        shapes.setProperty(i,"caption",content);fitPointText(i)
    }
    function finishTextEdit(cancel){
        if(!editingTextUid)return
        const uid=editingTextUid,before=textEditBefore,i=layerIndex(uid)
        const discard=cancel||(newTextSession&&i>=0&&!String(shapes.get(i).caption||"").trim())
        editingTextUid="";textEditBefore="";newTextSession=false;textSelectAll=false;textCaretStart=null;textCaretEnd=null
        if(discard&&before){
            // Step 24: restore() wipes the selection — keep the user's live
            // selection unless the discarded text node is part of it, and
            // never leave a dangling index behind.
            const priorShape=selectedShape, priorSel=selection.slice()
            const wasCurrent=priorShape===i||priorSel.indexOf(i)>=0
            restore(JSON.parse(before),false)
            if(wasCurrent){
                selection=priorSel.filter(function(s){return s!==i&&s>=0&&s<shapes.count})
                selectedShape=selection.indexOf(priorShape)>=0?priorShape:(selection.length?selection[selection.length-1]:-1)
            }else{
                selection=priorSel.filter(function(s){return s>=0&&s<shapes.count})
                selectedShape=priorShape>=0&&priorShape<shapes.count?priorShape:-1
            }
        }
        else if(before)record(before)
    }
    function newText(x,y,box,host){
        const before=snapshot(), uid="node-"+(++serial)
        const px=snapEnabled?Drawing.nearest(x,gridSpec.x):x,py=snapEnabled?Drawing.nearest(y,gridSpec.y):y
        shapes.append(Tools.copy({uid:uid,label:"Text",kind:"Text",sx:box?box.sx:px,sy:box?box.sy:py,sw:box?box.sw:.1,sh:box?box.sh:.06,
            tint:"#000000",caption:"",padding:box?4:0,autoText:!box,paragraphText:!!box,fontSize:box?16:32,leading:100,stroke:0,parentUid:host||""}))
        const i=shapes.count-1;fitPointText(i);beginTextEdit(i,false,null,null,before)
    }
    function shapeTextFrame(i){
        if(i<0)return null
        const o=shapes.get(i)
        if(o.angle||o.skew||o.skewY||!["Rectangle","Frame","Ellipse"].includes(o.kind)||o.ellipseMode!=="Ellipse")return null
        const inset=o.kind==="Ellipse"?.15:0
        return {sx:o.sx+o.sw*inset,sy:o.sy+o.sh*inset,sw:o.sw*(1-2*inset),sh:o.sh*(1-2*inset),host:o.kind==="Frame"?o.uid:""}
    }
    function setTextBend(index,value){
        if(index<0||index>=shapes.count||shapes.get(index).kind!=="Text"||shapes.get(index).locked)return
        const bend=Drawing.clamp(value,-400,400)
        shapes.setProperty(index,"textCurve",Math.abs(bend)<.5?0:bend)
        pickRevision++
    }
    function adjustTextCurve(index,bend,tracking) {
        setTextBend(index,bend)
        if(tracking===undefined)return
        const o=shapes.get(index)
        const value=Drawing.clamp(Math.round(tracking*10)/10,-o.fontSize*.4,48)
        shapes.setProperty(index,"textTracking",value)
    }
    function setTextMode(isParagraph){
        const i=selectedShape;if(i<0||shapes.get(i).kind!=="Text"||shapes.get(i).templateNode)return
        const before=snapshot();shapes.set(i,{paragraphText:isParagraph,autoText:!isParagraph,padding:isParagraph?4:0})
        fitPointText(i);pickRevision++;record(before)
    }
    function restore(data,resetGeneration) {
        if(resetGeneration===undefined)resetGeneration=true
        if(resetGeneration)resetSceneGeneration()
        editingTextUid="";textEditBefore="";newTextSession=false;textSelectAll=false;textCaretStart=null;textCaretEnd=null
        if(!Array.isArray(data)){extendedHeight=data.height||0;framePreset=[375,390,768,1440].includes(data.width)?data.width:0;data=data.nodes}
        selectedNodes=[]
        selectedShape = -1; selection=[]; shapes.clear()
        for (let i=0;i<data.length;i++) {
            const o=Tools.syncTwins(Tools.copy(data[i]))
            const patch=Vector.fitBox(o)
            shapes.append(patch?Object.assign(o,patch):o)
        }
        for(const o of data)ensureGoogleFont(o)
    }
    Shortcut { sequence: "Ctrl+Z"; enabled: navigation.visible && panel.past.length > 0 && !(panel.activeFocusItem instanceof TextInput) && !(panel.activeFocusItem instanceof TextEdit); onActivated: panel.undo() }
    Shortcut { sequences: ["Ctrl+Y", "Ctrl+Shift+Z"]; enabled: navigation.visible && panel.future.length > 0 && !(panel.activeFocusItem instanceof TextInput) && !(panel.activeFocusItem instanceof TextEdit); onActivated: panel.redo() }
    function undo() {
        if (!past.length) return
        const previousHeight=contentHeightPx
        future = future.concat([snapshot()]); restore(JSON.parse(past[past.length-1])); past = past.slice(0,-1)
        if(contentHeightPx<previousHeight)clampPagePan()
    }
    function redo() { if (!future.length) return; past = past.concat([snapshot()]); restore(JSON.parse(future[future.length-1])); future = future.slice(0,-1) }
    function reparent(index, uid) {
        if(index<0||index>=shapes.count)return
        uid=String(uid||"")
        const original=shapes.get(index).uid, byUid=new Map()
        for(let i=0;i<shapes.count;i++){const o=shapes.get(i);byUid.set(o.uid,o)}
        if(uid===original){exportMessage="A layer cannot parent itself";return}
        if(uid&&!byUid.has(uid)){exportMessage="Parent layer no longer exists: "+uid;return}
        let cursor=uid;const seen=new Set()
        while(cursor){
            if(cursor===original||seen.has(cursor)){exportMessage="Parent cycle detected";return}
            seen.add(cursor);const next=byUid.get(cursor)
            if(!next){exportMessage="Parent layer no longer exists: "+cursor;return}
            cursor=next.parentUid
        }
        change(index,"parentUid",uid)
    }
    function saveProjectTo(destination){
        try{
            const message=designExporter.saveProject(JSON.stringify(projectPayload()),destination)
            if(!message)rememberProject(destination)
            return message||"Project saved"
        }catch(e){return "Project save failed: "+e.message}
    }
    // Extracted to ProjectSaveDialog.qml; `projectSave` stays the public id.
    ProjectSaveDialog {
        id: projectSave
        panel: panel
    }
    // Extracted to ProjectOpenDialog.qml; `projectOpen` stays the public id.
    ProjectOpenDialog {
        id: projectOpen
        panel: panel
    }
    // Wireframe mode badge: "Trigger -> Action [target]" for one node's action record.
    function wireBadge(o) {
        try {
            const e = Tools.twin(o,"event")
            if (!e || !e.targetType) return ""
            const schema = JSON.parse(actionSchemaJson)
            const trigger = (schema.triggers.find(function(t){return t.id===e.trigger})||{}).name || e.trigger || ""
            const actionDef=schema.actions.find(function(a){return a.id===e.targetType})||{}
            const action=actionDef.name||e.targetType
            if(actionDef.target==="item"&&e.targetPageId&&pages[activePage]&&e.targetPageId!==pages[activePage].id)
                return "Invalid event: cross-page item target"
            let target = ""
            if (e.targetType === "page" || e.targetType === "anchor") {
                const p = pages.find(function(pg){return pg.id===e.targetPageId})
                target = p ? p.name : (e.targetPageId || "")
                if (e.targetType === "anchor") {
                    let label = e.targetId || ""
                    for (let i = 0; i < shapes.count; ++i) {
                        const n = shapes.get(i)
                        if (n.uid === e.targetId) { label = n.label || n.caption || n.uid; break }
                    }
                    target += " › " + label
                }
            } else if (e.targetType === "link") {
                target = e.url || ""
            } else if (e.targetType === "variable") {
                target = (e.variable || "") + "=" + (e.value || "")
            } else if (e.targetId) {
                for (let i = 0; i < shapes.count; ++i) {
                    const n = shapes.get(i)
                    if (n.uid === e.targetId) { target = n.label || n.caption || n.uid; break }
                }
                if (!target) target = e.targetId
            }
            return trigger + " → " + action + (target ? " [" + target + "]" : "")
        } catch (err) {
            return "Invalid event: "+err.message
        }
    }
    function orderedObjects() {
        let result = []
        for (let i = 0; i < shapes.count; ++i) {
            const o = shapes.get(i)
            const copy = Tools.copy(o); copy.order = i; result.push(copy)
        }
        return result.sort(function(a,b) { return a.sy - b.sy || a.sx - b.sx || a.order - b.order })
    }
    onResponsivePreviewChanged: resetView()
    function sourcePayload(){
        return {mobile:layoutMode==="Mobile app",height:contentHeightPx,stack:projectStack,placement:"canvas",
            static_no_js:staticNoJs,items:nodes(),pages:savedPages(),assets:collectAssets(),projectDirectory:projectDirectory}
    }
    function exportSource(destination){
        try{return designExporter.saveSource(projectName,JSON.stringify(sourcePayload()),destination)}
        catch(e){return "Source export failed: "+e.message}
    }
    function exportHandoff(destination){
        try{return designExporter.saveHandoff(projectName,JSON.stringify(savedPages()),destination)}
        catch(e){return "Handoff export failed: "+e.message}
    }
    // Extracted to HandoffExportDialog.qml; `handoffExport` stays the public id.
    HandoffExportDialog {
        id: handoffExport
        panel: panel
    }
    // Extracted to SourceFolderDialog.qml; `sourceFolderDialog` stays the public id.
    SourceFolderDialog {
        id: sourceFolderDialog
        panel: panel
    }
    Inspector {
        id: inspector
        anchors.centerIn: parent
        onSetValue: function(key, value) { if (panel.selectedShape >= 0) panel.change(panel.selectedShape,key,value) }
    }
    property bool snapEnabled: true
    readonly property var gridSpec: Drawing.grid(frameWidth<600,contentHeightPx,frameWidth)
    property string tool: "Select"
    property var pickPivot: null
    property int pickRevision: 0
    // Step 42 (T5): ListModel.setProperty does not re-run get()-based text
    // bindings — the side-count button bumps this after each menu pick so
    // its label refreshes (same revision-counter pattern as pickRevision).
    property int polygonSidesTick: 0
    onSelectedShapeChanged: { if (!handleDrag.active) pickPivot=null; pickRevision++; syncBehaviour(); livePreviewTimer.restart() }
    onSelectionChanged: { if (!handleDrag.active) pickPivot=null; pickRevision++; livePreviewTimer.restart() }
    onActivePageChanged: livePreviewTimer.restart()
    property bool freehandPick:false
    property string previousTool:"Shape"
    property bool toolKeys:navigation.visible&&!responsivePreview&&!(panel.activeFocusItem instanceof TextInput)&&!(panel.activeFocusItem instanceof TextEdit)
    property var pendingCrop:null
    // Step 41 (T12): one-hop stash — leaving Crop with a pending marquee
    // MOVES it here (before the unconditional null in onToolChanged);
    // re-entering Crop MOVES it back and consumes the stash, so an already-
    // applied box can never resurrect on a later Crop re-entry.
    property var pendingCropStash:null
    // Step 38c (D1): a non-composable crop never silently no-ops — the bar
    // posts a one-line hint on the existing status mechanism instead.
    onPendingCropChanged: { if(pendingCrop && !cropComposable()) exportMessage="Crop: no selected object can be cropped in this mode" }
    // Step 38c (T8): In/Out mode toggle — reassigns the whole object so the
    // QML bindings observe the change (member mutation is not observable).
    function setCropMode(mode){ if(!pendingCrop)return; pendingCrop=Object.assign({},pendingCrop,{mode:mode}) }
    // Step 38c (D1): at least one selected node would actually crop in the
    // current mode — gates Apply/Return so a non-composable crop can never
    // silently no-op (the bar posts the hint above via onPendingCropChanged).
    function cropComposable(){
        const box=pendingCrop; if(!box)return false
        const out=box.mode==="Out"
        for(const i of selectedIndices()){
            const o=shapes.get(i); if(o.angle||o.skew||o.skewY||o.flipX||o.flipY||!o.sw||!o.sh||["Text","Icon","Design Section"].includes(o.kind))continue
            if(out?(o.crop||o.clipL||o.clipT||o.clipR||o.clipB||o.cropMode==="Out"):o.cropMode==="Out")continue
            const l=Math.max(o.sx+o.clipL*o.sw,box.sx),t=Math.max(o.sy+o.clipT*o.sh,box.sy)
            const r=Math.min(o.sx+(1-o.clipR)*o.sw,box.sx+box.sw),b=Math.min(o.sy+(1-o.clipB)*o.sh,box.sy+box.sh)
            if(r>l&&b>t)return true
        }
        return false
    }
    function pickMode(freehand){freehandPick=freehand;tool="Select"}
    function applyCrop() {
        if(!pendingCrop)return
        const box=pendingCrop,before=snapshot();pendingCrop=null
        const outMode=box.mode==="Out"
        for(const i of selectedIndices()){
            const o=shapes.get(i);if(o.angle||o.skew||o.skewY||o.flipX||o.flipY||!o.sw||!o.sh||["Text","Icon","Design Section"].includes(o.kind))continue
            if(outMode){
                // T8c Out: crop-fresh nodes only — same inset math as In,
                // plus the mode tag so the render keeps the outside.
                if(o.crop||o.clipL||o.clipT||o.clipR||o.clipB||o.cropMode==="Out")continue
                const l=Math.max(o.sx+o.clipL*o.sw,box.sx),t=Math.max(o.sy+o.clipT*o.sh,box.sy)
                const r=Math.min(o.sx+(1-o.clipR)*o.sw,box.sx+box.sw),b=Math.min(o.sy+(1-o.clipB)*o.sh,box.sy+box.sh)
                if(r>l&&b>t)shapes.set(i,{clipL:(l-o.sx)/o.sw,clipT:(t-o.sy)/o.sh,clipR:(o.sx+o.sw-r)/o.sw,clipB:(o.sy+o.sh-b)/o.sh,cropMode:"Out"})
                continue
            }
            // In: skip Out nodes (D1 — composition is In∘In only).
            if(o.cropMode==="Out")continue
            const l=Math.max(o.sx+o.clipL*o.sw,box.sx),t=Math.max(o.sy+o.clipT*o.sh,box.sy)
            const r=Math.min(o.sx+(1-o.clipR)*o.sw,box.sx+box.sw),b=Math.min(o.sy+(1-o.clipB)*o.sh,box.sy+box.sh)
            if(r>l&&b>t)shapes.set(i,{clipL:(l-o.sx)/o.sw,clipT:(t-o.sy)/o.sh,clipR:(o.sx+o.sw-r)/o.sw,clipB:(o.sy+o.sh-b)/o.sh})
        }
        record(before)
    }
    // R10(a): with the Crop tool active and exactly one crop-able shape
    // selected, the frame defaults to that shape's post-crop bounds (the
    // same single source the grips and outline use) until the user drags a
    // new box (activeBox) or a fresh pendingCrop exists. Never feeds
    // applyCrop (which reads pendingCrop only) and never mutates content.
    function selectionCropBox(){
        if(panel.tool!=="Crop")return null
        const chosen=selectedIndices()
        if(chosen.length!==1)return null
        const item=renderedObjects.itemAt(chosen[0])
        if(!item)return null
        if(!["Path","Rectangle","Ellipse","Polygon","Section"].includes(item.node.kind))return null
        const v=item.selectionBox
        const tl=item.mapToItem(pointer,v.l,v.t), br=item.mapToItem(pointer,v.r,v.b)
        return {sx:Math.min(tl.x,br.x)/design.width, sy:Math.min(tl.y,br.y)/design.height,
                sw:Math.abs(br.x-tl.x)/design.width, sh:Math.abs(br.y-tl.y)/design.height}
    }
    function arrangeSelection(action){
        const roots=selectionRoots(), boxes=[], members=new Map()
        if(roots.length<2)return
        for(const root of roots){
            const list=expandSelection([root],false),points=[]
            for(const i of list)points.push(...design.objectPolygon(i))
            if(!points.length)continue
            members.set(root,list)
            const xs=points.map(function(p){return p[0]}),ys=points.map(function(p){return p[1]})
            boxes.push({id:root,l:Math.min(...xs),r:Math.max(...xs),t:Math.min(...ys),b:Math.max(...ys)})
        }
        const before=snapshot()
        for(const offset of Gesture.arrange(boxes,action))for(const i of members.get(offset.id)){
            const o=shapes.get(i);shapes.set(i,{sx:o.sx+offset.dx,sy:o.sy+offset.dy})
        }
        pickPivot=null;pickRevision++;record(before)
    }
    function zoomToBox(box,widthOnly){
        if(!box||box.sw<=0||box.sh<=0)return
        const point=design.mapToItem(viewport,(box.sx+box.sw/2)*design.width,(box.sy+box.sh/2)*design.height)
        const ratio=Math.min((viewport.width-36)/(box.sw*design.width),widthOnly?Infinity:(viewport.height-36)/(box.sh*design.height))
        zoomAt(ratio/zoom,point.x,point.y);panX+=viewport.width/2-point.x;panY+=viewport.height/2-point.y
    }
    function zoomToSelection(){
        const box=handleDrag.box;if(!box)return
        zoomToBox({sx:box.l/design.width,sy:box.t/design.height,sw:(box.r-box.l)/design.width,sh:(box.b-box.t)/design.height},false)
    }
    Shortcut {sequence:"Space";enabled:panel.toolKeys&&!pointer.pressed&&!segmentPointer.pressed;onActivated:if(panel.tool==="Select")panel.tool=panel.previousTool;else panel.tool="Select"}
    Shortcut {sequence:"F8";enabled:panel.toolKeys;onActivated:panel.tool="Text"}
    Shortcut {sequence:"F2";enabled:panel.toolKeys;onActivated:panel.tool="Zoom"}
    Shortcut {sequence:"Ctrl+Q";enabled:panel.toolKeys&&panel.selectedShape>=0;onActivated:panel.convertSelection()}
    Shortcut {sequence:"Alt+Shift+A";enabled:panel.toolKeys;onActivated:panel.objectGuides=!panel.objectGuides}
    Shortcut {sequence:"Return";enabled:panel.toolKeys&&panel.tool==="Crop"&&panel.cropComposable();onActivated:panel.applyCrop()}
    Shortcut {sequence:"Escape";enabled:panel.toolKeys&&panel.tool==="Crop"&&!!panel.pendingCrop;onActivated:panel.pendingCrop=null}
    property bool objectGuides:true
    function selectionRoots() {
        if(selectedShape<0)return []
        return (selection.includes(selectedShape)?selection:[selectedShape]).filter(function(i){return i>=0 && i<shapes.count && !shapes.get(i).locked && !shapes.get(i).hidden})
    }
    function layerIndex(uid) {
        for(let i=0;i<shapes.count;i++)if(shapes.get(i).uid===uid)return i
        return -1
    }
    function groupRoot(index) {
        let current=index
        for(let steps=0;steps<shapes.count;steps++){
            const uid=shapes.get(current).groupUid
            if(!uid)break
            const parent=layerIndex(uid)
            if(parent<0||parent===current||shapes.get(parent).kind!=="Group")break
            current=parent
        }
        return current
    }
    function expandSelection(roots, includeGroups) {
        const ids=new Set(roots.map(function(i){return shapes.get(i).uid}))
        const groups=new Map()
        for(let i=0;i<shapes.count;i++){const o=shapes.get(i);if(o.kind==="Group")groups.set(o.uid,{parent:o.groupUid,disabled:o.locked||o.hidden})}
        let result=[]
        for(let i=0;i<shapes.count;i++){
            const o=shapes.get(i)
            if(o.locked||o.hidden||(!includeGroups&&o.kind==="Group"))continue
            let uid=o.groupUid,match=ids.has(o.uid),disabled=false
            for(let j=0;uid&&j<groups.size;j++){
                const g=groups.get(uid);if(!g)break
                if(g.disabled){disabled=true;break}
                if(ids.has(uid))match=true
                uid=g.parent
            }
            if(match&&!disabled)result.push(i)
        }
        return result
    }
    function selectedIndices() {return expandSelection(selectionRoots(),false)}
    function isGroupSelected() {
        const roots=selectionRoots();return roots.length===1&&shapes.get(roots[0]).kind==="Group"
    }
    function mirrorSelection(horizontal) {
        const indices=selectedIndices(), bounds=handleDrag.box
        if(!indices.length||!bounds||responsivePreview)return
        const before=snapshot(), primary=shapes.get(indices[0])
        const cx=indices.length===1?primary.sx+primary.sw/2:(bounds.l+bounds.r)/(2*design.width)
        const cy=indices.length===1?primary.sy+primary.sh/2:(bounds.t+bounds.b)/(2*design.height)
        for(const i of indices){
            const o=Tools.copy(shapes.get(i)), item=renderedObjects.itemAt(i)
            const oldOrigin=item?item.mapToItem(design,0,0):null
            // Reflect in artboard coordinates, including already rotated/skewed objects.
            let sx=horizontal?2*cx-o.sx-o.sw:o.sx,sy=horizontal?o.sy:2*cy-o.sy-o.sh
            shapes.set(i,{sx:sx,sy:sy,flipX:horizontal?!o.flipX:o.flipX,flipY:horizontal?o.flipY:!o.flipY})
            // Skew is applied at the local origin; compensate its translation.
            if(oldOrigin&&(o.skew||o.skewY)){
                const current=item.mapToItem(design,0,0)
                const x=horizontal?2*cx*design.width-oldOrigin.x:oldOrigin.x
                const y=horizontal?oldOrigin.y:2*cy*design.height-oldOrigin.y
                shapes.set(i,{sx:sx+(x-current.x)/design.width,sy:sy+(y-current.y)/design.height})
            }
        }
        if(pickPivot)pickPivot=[horizontal?2*cx*design.width-pickPivot[0]:pickPivot[0],horizontal?pickPivot[1]:2*cy*design.height-pickPivot[1]]
        pickRevision++;record(before)
    }
    function rotationReference() {
        const indices=selectedIndices()
        return indices.includes(selectedShape)?selectedShape:indices.length?indices[0]:-1
    }
    function rotateSelectionTo(angle) {
        const ref=rotationReference();if(ref<0||!Number.isFinite(angle))return
        const data=selectionData(), b=handleDrag.box, before=snapshot()
        data.width=design.width;data.height=design.height;data.primary=shapes.get(ref).uid;data.pivot=pickPivot
        if(!data.pivot&&data.ids.length===1){
            const o=shapes.get(ref);data.pivot=[(o.sx+o.sw/2)*design.width,(o.sy+o.sh/2)*design.height]
        }
        if(b)data.bounds=[b.l,b.t,b.r,b.b]
        pickController.rotateTo(JSON.stringify(data),angle)
        record(before)
    }
    function outlineTargets() {
        return selectedIndices().filter(i=>["Text","Icon","Frame","Section","Rectangle","Ellipse","Polygon","Path"].includes(shapes.get(i).kind))
    }
    function outlineWidth(o) {
        if(o.kind==="Text")return o.textStroke
        if(o.kind==="Icon")return o.stroke*Math.min(o.sw*gridSpec.w,o.sh*contentHeightPx)/24
        return o.stroke
    }
    function setOutlineSize(width) {
        const indices=outlineTargets();if(!indices.length)return
        const before=snapshot()
        for(const i of indices) {
            const o=shapes.get(i)
            if(o.kind==="Text"){shapes.setProperty(i,"textStroke",width);fitPointText(i)}
            else if(o.kind==="Icon")shapes.setProperty(i,"stroke",width*24/Math.max(.001,Math.min(o.sw*gridSpec.w,o.sh*contentHeightPx)))
            else shapes.setProperty(i,"stroke",width)
        }
        record(before)
    }
    function templatePartIndices() {
        if(selectedShape<0||selectedShape>=shapes.count||!shapes.get(selectedShape).templateNode)return []
        const all=nodes(), current=all[selectedShape], included=new Set()
        if(current.templateUid){
            for(const o of all)if(o.templateUid===current.templateUid)included.add(o.uid)
        } else {
            // Older saved templates predate membership IDs; follow their hierarchy and companion links.
            let root=current
            for(let i=0;i<all.length;i++){
                const parent=all.find(o=>o.uid===(root.companionUid||root.parentUid)&&o.templateNode)
                if(!parent||parent.uid===root.uid)break
                root=parent
            }
            included.add(root.uid)
            for(let pass=0;pass<all.length;pass++){
                let changed=false
                for(const o of all)if(o.templateNode&&!included.has(o.uid)&&(included.has(o.parentUid)||included.has(o.companionUid))){included.add(o.uid);changed=true}
                if(!changed)break
            }
        }
        const indices=[]
        all.forEach((o,i)=>{if(included.has(o.uid)&&!o.locked&&!o.hidden&&!o.canvasHidden)indices.push(i)})
        return indices
    }
    function selectTemplateParts(){
        const indices=templatePartIndices();if(!indices.length)return
        selection=indices;selectedShape=indices.includes(selectedShape)?selectedShape:indices[0]
        selectedNodes=[];pickPivot=null;pointer.transformMode=false;pickRevision++
        exportMessage="Selected "+indices.length+" editable template parts"
    }
    function mergeCandidates(allowSingle) {
        const indices=selectionRoots().sort((a,b)=>a-b)
        if(indices.length<(allowSingle?1:2))return []
        const parents=new Set(nodes().map(o=>o.parentUid).filter(Boolean))
        for(const i of indices){
            const o=shapes.get(i)
            if(parents.has(o.uid)||o.crop||o.clipL||o.clipT||o.clipR||o.clipB||o.canvasHidden||
                !(o.kind==="Path"&&!Vector.read(o).closed||o.kind==="Ellipse"&&o.ellipseMode==="Arc"))return []
        }
        return indices
    }
    property var manualMergeIds: []
    readonly property bool manualMerging: tool==="Shape"&&manualMergeIds.length>0
    function startManualMerge(ids) {
        tool="Shape";manualMergeIds=ids
        exportMessage="Drag an orange endpoint onto another endpoint to join them · Esc to finish"
    }
    Shortcut {
        sequence:"Escape"; enabled:panel.toolKeys&&panel.manualMerging
        onActivated:{panel.manualMergeIds=[];panel.exportMessage=""}
    }
    function mergeSelection() {
        const indices=mergeCandidates(true);if(!indices.length)return
        const items=indices.map(i=>Tools.copy(shapes.get(i)))
        if(indices.length===1){startManualMerge([items[0].uid]);return}
        const request=indices.map((i,k)=>design.mergeGeometry(i,items[k]))
        if(request.some(p=>!p)){exportMessage="Could not read one of the selected paths";return}
        const result=JSON.parse(pickController.mergePaths(JSON.stringify(request)))
        if(result.error){startManualMerge(items.map(o=>o.uid));return}
        const uid=installMergedPath(indices,result)
        if(!result.closed)startManualMerge([uid])
    }
    function joinManualEndpoints(source,target) {
        const a=layerIndex(source.uid),b=layerIndex(target.uid)
        if(a<0||b<0)return
        const indices=a===b?[a]:[a,b].sort((x,y)=>x-y)
        const parts=indices.map(i=>design.mergeGeometry(i,Tools.copy(shapes.get(i))))
        if(parts.some(p=>!p||p.closed))return
        const links=[indices.indexOf(a)*2+source.end,indices.indexOf(b)*2+target.end]
        const result=JSON.parse(pickController.mergePaths(JSON.stringify({parts:parts,manual:links})))
        if(result.error){exportMessage=result.error;return}
        const remaining=manualMergeIds.filter(uid=>uid!==source.uid&&uid!==target.uid)
        const uid=installMergedPath(indices,result)
        manualMergeIds=result.closed?remaining:remaining.concat([uid])
        if(manualMergeIds.length)exportMessage=result.closed?"Outline closed · drag another endpoint to continue":"Endpoints joined · drag the remaining endpoints to continue"
    }
    function installMergedPath(indices,result) {
        const items=indices.map(i=>Tools.copy(shapes.get(i)))
        const before=snapshot(), source=items[0], w=gridSpec.w,h=contentHeightPx
        const points=result.commands.map(op=>[op[op.length-2]/w,op[op.length-1]/h])
        const g=Gesture.path(points,result.closed)
        const n=Object.assign({},source,g,{kind:"Path",label:"Merged outline",vector:design.segmentVector(result.commands,g,w,h,result.closed),
            angle:0,skew:0,skewY:0,flipX:false,flipY:false,corner:0,fill:"None",semantic:"Auto",templateNode:false,companionUid:"",uiType:"",
            parentUid:items.every(o=>o.parentUid===source.parentUid)?source.parentUid:"",groupUid:items.every(o=>o.groupUid===source.groupUid)?source.groupUid:""})
        const patch=Vector.fitBox(n)
        for(let i=indices.length-1;i>=0;i--)shapes.remove(indices[i])
        shapes.insert(indices[0],Tools.copy(patch?Object.assign(n,patch):n))
        selection=[indices[0]];selectedShape=indices[0];selectedNodes=[];pickPivot=null;pointer.transformMode=false;pickRevision++
        exportMessage=result.closed?"Merged into one closed outline":"Merged into one open outline"
        record(before)
        return n.uid
    }
    function groupSelection() {
        const chosen=selectionRoots();if(chosen.length<2)return
        const before=snapshot(),uid="node-"+(++serial)
        for(const i of chosen)shapes.setProperty(i,"groupUid",uid)
        shapes.append(Tools.copy({uid:uid,kind:"Group",label:"Group",sx:0,sy:0,sw:0,sh:0,tint:"#ffffff",caption:"",padding:0}))
        selectedShape=shapes.count-1;selection=[selectedShape];record(before)
    }
    function ungroupSelection() {
        const roots=selectionRoots();if(roots.length!==1||shapes.get(roots[0]).kind!=="Group")return
        const idx=roots[0],g=shapes.get(idx), uid=g.uid,parent=g.groupUid,before=snapshot()
        let members=[]
        for(let i=0;i<shapes.count;i++){
            const o=shapes.get(i)
            if(o.groupUid===uid){members.push(o.uid);shapes.setProperty(i,"groupUid",parent)}
        }
        shapes.remove(idx)
        const indices=members.map(function(id){return panel.layerIndex(id)}).filter(function(i){return i>=0})
        selection=indices;selectedShape=indices.length?indices[indices.length-1]:-1;record(before)
    }
    function selectionData() {
        const indices=selectedIndices(), all=nodes()
        return {nodes:all,ids:indices.map(function(i){return all[i].uid})}
    }
    function orderSelection(action) {
        const before=snapshot(),all=nodes(),roots=selectionRoots(), rootIds=roots.map(function(i){return all[i].uid})
        const data={nodes:all,ids:expandSelection(roots,true).map(function(i){return all[i].uid})}
        if(!data.ids.length)return
        restore(JSON.parse(pickController.order(JSON.stringify(data),action)),false)
        const indices=rootIds.map(function(uid){return panel.layerIndex(uid)}).filter(function(i){return i>=0})
        selection=indices;selectedShape=indices.length?indices[indices.length-1]:-1;record(before)
    }
    property int pasteCount:0
    readonly property bool objectCommands: toolKeys&&!editingTextUid&&!pointer.pressed&&!segmentPointer.pressed&&!handleDrag.active&&!heightDrag.pressed
    Connections {target:objectClipboard;function onChanged(){panel.pasteCount=0}}
    function selectionClipboard() {
        const all=nodes(), roots=selectionRoots().map(i=>all[i].uid), included=new Set(roots)
        let added=true
        while(added){
            added=false
            for(const o of all)if(!included.has(o.uid)&&(included.has(o.groupUid)||included.has(o.parentUid))){included.add(o.uid);added=true}
        }
        return {version:1,width:gridSpec.w,height:contentHeightPx,roots:roots,layers:all.filter(o=>included.has(o.uid))}
    }
    function copyObjects() {
        const data=selectionClipboard()
        if(data.layers.length)objectClipboard.copy(JSON.stringify(data))
    }
    function cloneLayers(data,offset,selectCopies) {
        if(!data.layers.length)return
        const before=selectCopies?snapshot():null, ids=new Map(), used=new Set(nodes().map(o=>o.uid)), roots=new Set(data.roots)
        const ratioX=data.width/gridSpec.w,ratioY=data.height/contentHeightPx
        let dx=offset/gridSpec.w,dy=offset/contentHeightPx
        if(offset){
            // Keep a bundle that fits inside the page from drifting beyond its edges.
            for(const axis of ["x","y"]){
                const ratio=axis==="x"?ratioX:ratioY
                let lo=Infinity,hi=-Infinity
                for(const o of data.layers)if(o.kind!=="Group"){
                    // R5: rotation-aware bounds — true visual extent about the
                    // node's center (θ=0 reduces to the old s…s+size math).
                    const e=Footprint.boxExtent(o.sx,o.sy,o.sw,o.sh,o.angle)
                    lo=Math.min(lo,(axis==="x"?e.xLo:e.yLo)*ratio)
                    hi=Math.max(hi,(axis==="x"?e.xHi:e.yHi)*ratio)
                }
                if(hi-lo<=1){if(axis==="x")dx=Drawing.clamp(dx,-lo,1-hi);else dy=Drawing.clamp(dy,-lo,1-hi)}
            }
        }
        for(const o of data.layers){let uid;do{uid="node-"+(++serial)}while(used.has(uid));used.add(uid);ids.set(o.uid,uid)}
        const picked=[]
        for(const source of data.layers) {
            const o=Tools.copy(source)
            o.uid=ids.get(source.uid);o.templateUid=ids.get(source.templateUid)||"";o.groupUid=ids.get(source.groupUid)||"";o.parentUid=ids.get(source.parentUid)||"";o.companionUid=ids.get(source.companionUid)||""
            o.sx=source.sx*ratioX+dx;o.sy=source.sy*ratioY+dy;o.sw=source.sw*ratioX;o.sh=source.sh*ratioY
            shapes.append(o)
            if(roots.has(source.uid)&&!o.parentUid&&!o.groupUid)picked.push(shapes.count-1)
        }
        if(selectCopies){
            selection=picked;selectedShape=picked.length?picked[picked.length-1]:-1
            selectedNodes=[];pickPivot=null;pointer.transformMode=false;tool="Select";pickRevision++
            record(before)
        }
    }
    function pasteObjects() {
        const payload=objectClipboard.read();if(!payload)return
        cloneLayers(JSON.parse(payload),16*(1+pasteCount%6),true);pasteCount++
    }
    function duplicateObjects() { cloneLayers(selectionClipboard(),16,true) }
    function stamp() { cloneLayers(selectionClipboard(),0,false) }
    Shortcut { sequences:[StandardKey.Copy];enabled:panel.objectCommands&&panel.selectionRoots().length>0;onActivated:panel.copyObjects() }
    Shortcut { sequences:[StandardKey.Paste];enabled:panel.objectCommands&&!!objectClipboard&&objectClipboard.hasLayers;onActivated:panel.pasteObjects() }
    Shortcut { sequence:"Ctrl+D";enabled:panel.objectCommands&&panel.selectionRoots().length>0;onActivated:panel.duplicateObjects() }
    Shortcut { sequence:"Space"; autoRepeat:false; enabled: panel.tool==="Select" && pointer.pressed && pointer.moved; onActivated: panel.stamp() }
    Connections {
        target: pickController
        function onSceneUpdated(payload) {
            const data=JSON.parse(payload)
            for(const update of data.updates) {
                for(let i=0;i<shapes.count;i++)if(shapes.get(i).uid===update.uid){const changes=Object.assign({},update);delete changes.uid;if(changes.fontSize===undefined&&!shapes.get(i).autoText&&changes.sw!==undefined&&(Math.abs(changes.sw-shapes.get(i).sw)>1e-8||Math.abs(changes.sh-shapes.get(i).sh)>1e-8))changes.autoText=false;shapes.set(i,changes);break}
            }
            panel.pickPivot=data.pivot;panel.pickRevision++
            panel.rotationSnapAngle=data.angleSnap===undefined||data.angleSnap===null?-1:data.angleSnap
        }
    }
    property var selection: []
    property var selectedNodes: []
    readonly property int activeNode: selectedNodes.length ? selectedNodes[selectedNodes.length-1] : -1
    property int rectangleRadius: 0
    property var rectangleDraft: null
    property int rectangleStage: 0
    property bool rectangleAsPath: false
    onToolChanged: { if(editingTextUid)finishTextEdit(false);if(tool!=="Select")previousTool=tool;if(tool!=="Shape")manualMergeIds=[]; penPoints=[]; penHover=null; selectedNodes=[]; if(pendingCrop)pendingCropStash=pendingCrop; pendingCrop=null; if(tool==="Crop"&&pendingCropStash){pendingCrop=pendingCropStash;pendingCropStash=null}; cancelRectangle(); clearSegmentPreview(); segmentStatus=""; if(tool==="Virtual Segment Delete")design.prewarmSegmentScene();else design.dropSegmentScene() }
    function cancelRectangle() { rectangleController.cancel();rectangleDraft=null;rectangleStage=0 }
    Shortcut { sequence:"Escape"; enabled: panel.rectangleStage>0; onActivated: panel.cancelRectangle() }
    function convertIcon(index) {
        const o=Tools.copy(shapes.get(index)), parts=JSON.parse(assetBackend.editableContours(o.assetSvg))
        if(!parts.length){exportMessage="This icon has no supported vector contours";return}
        const before=snapshot(), converted=design.iconPathLayers(index,o,parts)
        if(!converted.length)return
        const used=new Set(nodes().map(n=>n.uid))
        const nextId=function(){let uid;do{uid="node-"+(++panel.serial)}while(used.has(uid));used.add(uid);return uid}
        shapes.remove(index)
        for(let i=0;i<converted.length;i++){
            const layer=converted[i];layer.uid=i?nextId():o.uid
            shapes.insert(index+i,Tools.copy(layer))
        }
        selection=converted.map((part,i)=>index+i);selectedShape=index
        pickPivot=null;pickRevision++;pointer.transformMode=false;tool="Select"
        record(before)
        exportMessage="Icon converted to "+converted.length+" editable vector "+(converted.length===1?"path":"paths")
    }
    function convertSelection() {
        if(selectedShape<0)return
        const o=Tools.copy(shapes.get(selectedShape))
        if(o.locked)return
        if(o.kind==="Icon"){convertIcon(selectedShape);return}
        if(!["Rectangle","Ellipse","Polygon","Section","Frame"].includes(o.kind))return
        const before=snapshot(), v=Vector.convert(o,o.sw*gridSpec.w,o.sh*gridSpec.h)
        shapes.set(selectedShape,{kind:"Path",vector:JSON.stringify(v),closed:v.closed}); fitVectorBox(selectedShape);tool="Shape"; record(before)
    }
    function reverseCurve(){
        if(selectedShape<0||shapes.get(selectedShape).kind!=="Path"||shapes.get(selectedShape).locked)return
        const v=Vector.read(shapes.get(selectedShape));v.nodes.reverse()
        for(const n of v.nodes){const previous=n.incoming;n.incoming=n.outgoing;n.outgoing=previous}
        selectedNodes=selectedNodes.map(function(i){return v.nodes.length-1-i});change(selectedShape,"vector",JSON.stringify(v))
    }
    function changeSegments(curved){
        if(selectedShape<0||shapes.get(selectedShape).kind!=="Path"||shapes.get(selectedShape).locked)return
        const v=Vector.read(shapes.get(selectedShape)), chosen=new Set(selectedNodes)
        for(let i=0;i<(v.closed?v.nodes.length:v.nodes.length-1);i++){
            const j=(i+1)%v.nodes.length;if(!chosen.has(i)||!chosen.has(j))continue
            const a=v.nodes[i],b=v.nodes[j]
            if(curved){
                const dx=b.x-a.x,dy=b.y-a.y
                a.outgoing=a.outgoing||{x:a.x+dx/3,y:a.y+dy/3};b.incoming=b.incoming||{x:b.x-dx/3,y:b.y-dy/3}
                a.type="corner";b.type="corner"
            }else {a.outgoing=null;b.incoming=null;a.type="corner";b.type="corner"}
        }
        change(selectedShape,"vector",JSON.stringify(v))
    }
    // Step 40 (T2): Shape right-click segment modal — Convert to Straight
    // Line / Make Curve. The resolve reuses the double-click flow's hit-test
    // (ShapeTool.begin -> hit(); begin()'s return for a segment hit IS the
    // node pair [i, j]), so no new controller slot was needed — and nothing
    // from begin() is applied to the panel unless an action actually fires.
    property var shapeSegTarget:null
    function shapeSegmentPopup(fx,fy,at){
        shapeSegTarget=null
        if(selectedShape<0)return
        const o=shapes.get(selectedShape)
        if(o.kind!=="Path"||o.locked)return
        // Exact localShape math (localShape reads the transient press state
        // shapeBox, which a right-click never sets) against the selected
        // object — flips mirror it back the same way the press path does.
        let lx=(fx-o.sx)/o.sw, ly=(fy-o.sy)/o.sh
        if(o.flipX)lx=1-lx
        if(o.flipY)ly=1-ly
        const v=Vector.convert(o,o.sw*gridSpec.w,o.sh*gridSpec.h)
        const data=JSON.parse(shapeController.begin(
            JSON.stringify(v),JSON.stringify(selectedNodes),
            lx,ly,o.sw*design.width,o.sh*design.height,9/zoom,false))
        if(data.mode!=="segment")return
        shapeSegTarget={index:selectedShape,pair:data.selected}
        segmentModal.popup(panel.contentItem,at)
    }
    function shapeSegmentConvert(curved){
        const t=shapeSegTarget;shapeSegTarget=null
        if(!t||t.index!==selectedShape||selectedShape<0)return
        const o=shapes.get(selectedShape)
        if(o.kind!=="Path"||o.locked)return
        // Same node-selection state the Segment-button path uses (both
        // segment endpoints chosen) — the standard handles reveal at once;
        // changeSegments() records exactly one undo entry via change().
        selectedNodes=[t.pair[0],t.pair[1]]
        changeSegments(curved)
    }
    Menu {
        id:segmentModal
        objectName:"shapeSegmentMenu"
        MenuItem {objectName:"segmentMenuToLine";text:"Convert to Straight Line";onTriggered:panel.shapeSegmentConvert(false)}
        MenuItem {objectName:"segmentMenuMakeCurve";text:"Make Curve";onTriggered:panel.shapeSegmentConvert(true)}
    }
    function insertPathNode(){
        if(selectedShape<0||activeNode<0)return
        const o=shapes.get(selectedShape)
        if(o.kind!=="Path"||o.locked)return
        const data=JSON.parse(shapeController.insertPoint(JSON.stringify(Vector.read(o)),activeNode,0.5))
        if(!data.selected.length)return
        const before=snapshot()
        shapes.set(selectedShape,{kind:"Path",vector:JSON.stringify(data.vector),closed:data.vector.closed})
        fitVectorBox(selectedShape);selectedNodes=data.selected;record(before)
    }
    function togglePathClosed(){
        if(selectedShape<0)return
        const o=shapes.get(selectedShape)
        if(o.kind!=="Path"||o.locked)return
        const next=JSON.parse(shapeController.toggleClosed(JSON.stringify(Vector.read(o))))
        const before=snapshot()
        shapes.set(selectedShape,{kind:"Path",vector:JSON.stringify(next),closed:next.closed})
        fitVectorBox(selectedShape);record(before)
    }
    function setNodeType(type) {
        if(selectedShape<0||activeNode<0)return
        const v=Vector.read(shapes.get(selectedShape))
        for(const i of selectedNodes) {
            const n=v.nodes[i];if(!n)continue
            n.type=type
            if(type!=="corner") {
                if(n.outgoing)Vector.handle(n,"outgoing",n.outgoing.x,n.outgoing.y,false)
                else if(n.incoming)Vector.handle(n,"incoming",n.incoming.x,n.incoming.y,false)
                else {
                    const next=v.nodes[i+1]||(v.closed?v.nodes[0]:null), prev=v.nodes[i-1]||(v.closed?v.nodes[v.nodes.length-1]:null)
                    const other=next||prev
                    if(other)Vector.handle(n,next?"outgoing":"incoming",n.x+(other.x-n.x)/3,n.y+(other.y-n.y)/3,false)
                }
            }
        }
        change(selectedShape,"vector",JSON.stringify(v))
    }
    property string segmentStatus: ""
    property bool segmentBetweenNodes: false
    onSegmentBetweenNodesChanged: { clearSegmentPreview();segmentStatus="" }
    property var segmentPreview: []
    property var segmentArea: null
    property var segmentTrace: []
    property var segmentGesture: null
    function clearSegmentPreview(){segmentPreview=[];segmentArea=null;segmentTrace=[];segmentGesture=null}
    Shortcut { sequence:"Escape";enabled:panel.toolKeys&&panel.tool==="Virtual Segment Delete"&&segmentPointer.pressed;onActivated:{segmentPointer.canceled=true;panel.clearSegmentPreview()} }
    Shortcut { sequence:"Escape";enabled:panel.toolKeys&&panel.tool==="Eraser"&&(pointer.activeBox||pointer.eraserArmed>=0);onActivated:{pointer.eraserCanceled=true;pointer.activeBox=null} }
    property var penPoints: []
    property var penHover: null
    function addPath(points, closed, source) {
        if(points.length<2)return
        // B5 (Step 26): pen-built paths force curve:0 — the Shape-tool curve
        // default stays in tools.js; only this pen entry point opts out.
        const node=source || Tools.copy({sx:0,sy:0,sw:0,sh:0,kind:"Path",curve:0,tint:ink.toString(),caption:"",padding:0})
        Object.assign(node,Gesture.path(points,closed),{kind:"Path",uid:"node-"+(++serial),label:"Path"})
        node.vector=""; shapes.append(Tools.copy(node)); selectedShape=shapes.count-1;fitVectorBox(selectedShape)
    }
    function finishPen(closed) { const before=snapshot(); addPath(penPoints,closed); penPoints=[]; record(before) }
    Shortcut { sequence:"Return"; enabled: panel.tool==="Pen" && panel.penPoints.length>0; onActivated: panel.finishPen(false) }
    Shortcut { sequence:"Escape"; enabled: panel.tool==="Pen" && panel.penPoints.length>0; onActivated: panel.finishPen(false) }
    property int selectedShape: -1
    property color ink: "#ffffff"
    ListModel { id: shapes }
    function erase() {
        if (selectedShape < 0) return
        if (shapes.get(selectedShape).locked) return
        if(tool==="Shape" && activeNode<0)return
        if(tool==="Shape" && activeNode>=0 && shapes.get(selectedShape).kind==="Path") {
            const v=Vector.read(shapes.get(selectedShape)); change(selectedShape,"vector",shapeController.deleteNodes(JSON.stringify(v),JSON.stringify(selectedNodes))); selectedNodes=[]
            return
        }
        const before=snapshot(), indices=expandSelection(selectionRoots(),true).sort(function(a,b){return b-a})
        for(const idx of indices) {
            const o=shapes.get(idx), uid=o.uid, parentUid=o.parentUid
            for(let i=0;i<shapes.count;i++){
                if(shapes.get(i).parentUid===uid)shapes.setProperty(i,"parentUid",parentUid)
                if(shapes.get(i).groupUid===uid)shapes.setProperty(i,"groupUid",o.groupUid)
            }
            shapes.remove(idx)
        }
        selectedShape=-1; selection=[]; record(before)
    }
    Shortcut { sequence: "Delete"; enabled: navigation.visible && !panel.editingTextUid && !(panel.activeFocusItem instanceof TextInput) && !(panel.activeFocusItem instanceof TextEdit); onActivated: panel.erase() }
    Shortcut { sequence: "Insert"; enabled: navigation.visible && panel.tool === "Shape" && panel.activeNode >= 0 && !(panel.activeFocusItem instanceof TextInput) && !(panel.activeFocusItem instanceof TextEdit); onActivated: panel.insertPathNode() }
    property real zoom: 1
    property real panX: 0
    property real panY: 0
    // Step 43 (T11): sticky Zoom click mode — default In (×1.25 at cursor).
    // A tool option, not gesture state: it persists across tool switches.
    property bool zoomModeIn:true
    function clampPagePan() {
        const bounds=Drawing.screen(viewport.width,viewport.height,layoutMode,contentHeightPx,frameWidth,deviceHeight)
        const minimum=Math.min(0,viewport.height-(bounds.y+bounds.h)*zoom-20)
        panY=Math.max(minimum,panY)
    }
    function zoomAt(factor, x, y) {
        const next = Math.max(0.4, Math.min(15, zoom * factor))
        panX = x - (x - panX) * next / zoom
        panY = y - (y - panY) * next / zoom
        zoom = next
    }
    function resetView() { zoom = 1; panX = 0; panY = 0 }

    Item {
        id: viewport
        anchors.fill: parent
        anchors.bottomMargin: navigation.visible ? navigation.height : 0
        anchors.topMargin: navigation.visible ? documentBar.y + documentBar.height : 0
        anchors.rightMargin: navigation.visible ? (layers.visible ? layers.width : 0) + swatchRail.width : 0
        anchors.leftMargin: navigation.visible ? toolbox.width + (templatesDock.visible?templatesDock.width:0) : 0
        clip: true
        Item {
            id: surface
            width: viewport.width
            height: Math.max(viewport.height,bounds.y+bounds.h+32)
            x: panel.panX
            y: panel.panY
            scale: panel.zoom
            transformOrigin: Item.TopLeft
            readonly property var bounds: Drawing.screen(width, viewport.height,panel.layoutMode,panel.responsivePreview?panel.foldHeight(panel.previewWidth):panel.contentHeightPx,panel.responsivePreview?panel.previewWidth:panel.frameWidth,panel.responsivePreview?panel.foldHeight(panel.previewWidth):panel.deviceHeight)
            ArtboardChrome { bounds:surface.bounds;grid:panel.responsivePreview?Drawing.grid(panel.previewWidth<600,panel.foldHeight(panel.previewWidth),panel.previewWidth):panel.gridSpec;paper:panel.showPaper;columns:panel.showColumns||panel.wireframeMode;showBaseline:panel.showBaseline;pageName:panel.pages[panel.activePage]?panel.pages[panel.activePage].name:"" }
            Item {
                id: design
                x: surface.bounds.x; y: surface.bounds.y
                width: surface.bounds.w; height: surface.bounds.h
                clip: true
                visible: !panel.responsivePreview
                // Wireframe mode: a pure overlay of outlines, labels and action
                // badges. It never changes coordinates or the exported structure.
                Item {
                    id: wireframeLayer
                    objectName: "wireframeLayer"
                    anchors.fill: parent
                    visible: panel.wireframeMode
                    z: 1000
                    Repeater {
                        model: shapes
                        delegate: Item {
                            id: wfItem
                            property var node: model
                            x: node.sx * design.width; y: node.sy * design.height
                            width: node.sw * design.width; height: node.sh * design.height
                            visible: !node.hidden && !node.canvasHidden && node.kind !== "Group"
                            VS.Shape {
                                objectName: "wireframeOutline"
                                anchors.fill: parent
                                VS.ShapePath {
                                    fillColor: "transparent"
                                    strokeColor: "#3b82f6"
                                    strokeWidth: 1
                                    joinStyle: VS.ShapePath.MiterJoin
                                    PathSvg { path: "M0 0H" + width + "V" + height + "H0Z" }
                                }
                            }
                            Rectangle {
                                objectName: "wireframeLabelChip"
                                visible: (node.label || "") !== ""
                                x: 0; y: -12
                                width: Math.max(24, wireLabel.implicitWidth + 8); height: 11
                                radius: 2
                                color: "#3b82f6"
                                Text {
                                    id: wireLabel
                                    anchors.centerIn: parent
                                    width: 120
                                    text: node.label || ""
                                    color: "white"
                                    font.pixelSize: 7
                                    elide: Text.ElideRight
                                    renderType: Text.QtRendering
                                }
                            }
                            Rectangle {
                                objectName: "wireframeBadgeChip"
                                visible: panel.wireBadge(node) !== ""
                                x: 0; y: wfItem.height + 1
                                width: Math.max(24, wireBadgeText.implicitWidth + 8); height: 11
                                radius: 2
                                color: "#7c3aed"
                                Text {
                                    id: wireBadgeText
                                    anchors.centerIn: parent
                                    width: 220
                                    text: panel.wireBadge(node)
                                    color: "white"
                                    font.pixelSize: 7
                                    elide: Text.ElideRight
                                    renderType: Text.QtRendering
                                }
                            }
                            Rectangle {
                                objectName: "behaviourBadgeChip"
                                visible: panel.behaviourBadge(node) !== ""
                                x: 0; y: wfItem.height + (panel.wireBadge(node) !== "" ? 13 : 1)
                                width: Math.max(24, behaviourBadgeText.implicitWidth + 8); height: 11
                                radius: 2
                                color: "#0f766e"
                                Text {
                                    id: behaviourBadgeText
                                    anchors.centerIn: parent
                                    width: 220
                                    text: panel.behaviourBadge(node)
                                    color: "white"
                                    font.pixelSize: 7
                                    elide: Text.ElideRight
                                    renderType: Text.QtRendering
                                }
                            }
                        }
                    }
                }
                Repeater {
                    id: renderedObjects
                    model: shapes
                    delegate: Item {
                        id: obj
                        property var node: model
                        z:panel.editingTextUid===node.uid&&node.kind==="Text"?100:0
                        x: node.sx * design.width; y: node.sy * design.height
                        width: node.sw * design.width; height: node.sh * design.height
                        visible: !node.hidden && !node.canvasHidden && node.kind!=="Group"
                        rotation: node.angle
                        transform: [Matrix4x4 { matrix: Qt.matrix4x4(1,Math.tan(obj.node.skew*Math.PI/180),0,0, Math.tan(obj.node.skewY*Math.PI/180),1,0,0, 0,0,1,0, 0,0,0,1) },
                            Scale { origin.x:obj.width/2; origin.y:obj.height/2; xScale:obj.node.flipX?-1:1; yScale:obj.node.flipY?-1:1 }]
                        readonly property real unit: design.width / panel.gridSpec.w
                        readonly property var style: Tools.copy(node)
                        // R4/R10 single source of truth: the visible post-crop
                        // bounds (CropBounds mirrors VectorShapeItem's clipper).
                        readonly property var visibleBox: CropBounds.visibleRect(node, width, height)
                        // Chrome outline rect: ink ∩ visible — full-box/path
                        // bounds when uncropped (byte-identical to today),
                        // exactly the crop rectangle when cropped.
                        readonly property var selectionBox: CropBounds.outlineRect(textInkBounds, node, width, height)
                        function captionFor(n) {
                            const ui = n.uiType || ""
                            if (n.iconSide)
                                return ui === "facet-brand" || ui === "facet-extra" ? n.caption + "   (" + n.uiLabel + ")"
                                     : ui === "command-trigger" ? n.caption + "   Ctrl K" : n.caption
                            if (n.semantic === "table")
                                return "Order                Customer                Status\n#1042                 Avery                    Paid\n#1041                 Sam                      Pending\n#1040                 Morgan                 Paid"
                            if (n.semantic === "input")
                                return n.caption || ({select:"Choose an option   ▾",checkbox:"☐",radio:"◯",switch:"○ ━",range:"━━━━●━━",file:"Choose file",date:"YYYY-MM-DD"}[ui] || "Enter value…")
                            switch (ui) {
                            case "trigger-button": return n.caption.toUpperCase() + "   ═"
                            case "dropdown-trigger": case "mega-trigger": return n.caption + "  ▾"
                            case "command-trigger": return n.caption + "   Ctrl K"
                            case "crumb-folder": return n.sw * panel.gridSpec.w < 36 ? "… /" : n.caption + " /"
                            case "crumb-root": return n.caption + " /"
                            case "tree-folder": return "▾  " + n.caption
                            case "drill-next": return n.caption + "   ›"
                            case "facet-brand": case "facet-extra": return "☐  " + n.caption + "   (" + n.uiLabel + ")"
                            case "facet-stock": return "○  " + n.caption
                            }
                            if (/^(dock|mini|inset|hover)-/.test(ui) && n.uiLabel) return n.uiLabel + "   " + n.caption
                            return n.caption
                        }
                        function centersLabel(n) {
                            if (n.uiFill || n.semantic === "input" || n.uiType === "sticky-tab") return true
                            return /^(nav|pill|double|promo|trigger|dropdown|mega|editorial|command|workspace|crumb|sidebar|dock|mini|inset|hover|tree|dual|drill|facet|toc|offcanvas|kit)-/.test(n.uiType || "")
                        }
                        Rectangle { visible: obj.node.shadow > 0 && obj.node.kind !== "Text"; anchors.fill: parent; anchors.topMargin: obj.node.shadow*obj.unit; anchors.bottomMargin: -anchors.topMargin; color: "#33000000"; radius: obj.node.corner*obj.unit }
                        Loader {
                            anchors.fill:parent
                            active:obj.node.kind!=="Icon" && obj.node.kind!=="Text" && obj.node.kind!=="Design Section"
                            sourceComponent:VectorShapeItem {styleData:obj.style;unit:obj.unit}
                        }
                        VectorGlyph {
                            anchors.fill:parent;visible:obj.node.kind==="Icon"
                            pathData:visible&&assetBackend?assetBackend.path(obj.node.assetSvg):""
                            ink:obj.node.tint;weight:obj.node.stroke
                            filledPathData:visible&&assetBackend?assetBackend.filledPath(obj.node.assetSvg):""
                        }
                        VS.Shape {
                            id:sectionGuide
                            visible:obj.node.kind==="Design Section";anchors.fill:parent
                            VS.ShapePath {
                                fillColor:"transparent";strokeColor:"#a68cff";strokeWidth:1/panel.zoom;joinStyle:VS.ShapePath.MiterJoin
                                PathSvg { path:"M0 0H"+sectionGuide.width+"V"+sectionGuide.height+"H0Z" }
                            }
                            Label {anchors.left:parent.left;anchors.top:parent.top;anchors.margins:5;text:obj.node.label;color:"#8d68de";font.bold:true;font.pixelSize:12/panel.zoom}
                        }
                        Rectangle {
                            anchors.fill:parent;visible:obj.node.kind==="Text"&&(!!obj.node.uiFill||obj.node.semantic==="input"||String(obj.node.uiType).startsWith("kit-")&&obj.node.stroke>0)
                            color:obj.node.uiFill||(obj.node.semantic==="input"?"#ffffff":"transparent");radius:Math.min(obj.height/2,(String(obj.node.uiType).startsWith("kit-")?obj.node.corner:String(obj.node.uiType).startsWith("pill-")?9999:8)*obj.unit)
                            border.color:obj.node.semantic==="input"?"#64748b":obj.node.outline;border.width:obj.node.semantic==="input"?Math.max(1,obj.unit):String(obj.node.uiType).startsWith("kit-")?obj.node.stroke*obj.unit:0
                        }
                        readonly property real bend:node.kind==="Text"?node.textCurve*unit:0
                        readonly property real curveBaseline:canvasText.y+canvasText.baselineOffset
                        readonly property real curveSpan:Math.max(1,canvasText.contentWidth)
                        readonly property real curveFrame:Math.max(1,canvasText.width)
                        readonly property real curveOrigin:canvasText.x+Math.max(0,curveFrame-curveSpan)*(node.alignment==="Center"?.5:node.alignment==="Right"?1:0)
                        readonly property point curveCenter:Qt.point(curveOrigin+curveSpan/2,curveBaseline+bend)
                        // B1 (Step 27): circular-arc guide — R=(s²/4+h²)/(2|h|)
                        // in canvas px, sweep flips with the sign of bend;
                        // bend ~ 0 is the straight (R→∞) limit.
                        readonly property real curveRadius:Math.abs(bend)<1e-9?0:(curveSpan*curveSpan/4+bend*bend)/(2*Math.abs(bend))
                        readonly property int curveSweep:bend>0?0:1
                        readonly property int curveLarge:Math.abs(bend)>curveSpan/2?1:0
                        Text {
                            id:canvasText
                            objectName: "canvas-text-"+obj.node.uid
                            anchors.fill: parent; anchors.margins: (String(obj.node.uiType).startsWith("kit-")?1:obj.node.uiFill?8:obj.node.padding) * obj.unit
                            anchors.leftMargin: obj.node.iconSide==="start"?obj.node.iconInset*obj.unit:anchors.margins
                            anchors.rightMargin: obj.node.iconSide==="end"?obj.node.iconInset*obj.unit:anchors.margins
                            z:1
                            visible: obj.node.kind === "Text"&&panel.editingTextUid!==obj.node.uid&&Math.abs(obj.bend)<.001
                            text: obj.captionFor(obj.node)
                            textFormat: Text.PlainText; color: obj.node.tint
                            verticalAlignment: obj.centersLabel(obj.node) ? Text.AlignVCenter : Text.AlignTop
                            font.pixelSize: Math.max(1,obj.node.fontSize*obj.unit)
                            font.family: obj.node.family; font.weight: obj.node.weight; font.italic:obj.node.italic; font.letterSpacing:obj.node.textTracking*obj.unit
                            lineHeight: obj.node.leading/100
                            horizontalAlignment: obj.node.alignment === "Center" ? Text.AlignHCenter : obj.node.alignment === "Right" ? Text.AlignRight : Text.AlignLeft
                            wrapMode: obj.node.autoText?Text.NoWrap:Text.Wrap; clip: !obj.node.autoText
                        }
                        Loader {
                            id:curveText;z:1
                            active:Math.abs(obj.bend)>=.001&&panel.editingTextUid!==obj.node.uid
                            readonly property real bleed:Math.abs(obj.bend)+Math.max(8,canvasText.font.pixelSize*2)
                            x:-bleed;y:-bleed;width:Math.max(obj.width,canvasText.x+obj.curveSpan)+2*bleed
                            height:Math.max(obj.height,canvasText.contentHeight+canvasText.y)+2*bleed
                            sourceComponent:CurvedTextItem {
                                fill:canvasText.color;outline:obj.node.outline;stroke:obj.node.textStroke*obj.unit
                                layoutSpec:JSON.stringify({text:canvasText.text,width:obj.curveFrame,bend:obj.bend,tracking:obj.node.textTracking*obj.unit,x:canvasText.x+curveText.bleed,
                                    baseline:obj.curveBaseline+curveText.bleed,fontSize:canvasText.font.pixelSize,family:obj.node.family,weight:obj.node.weight,
                                    italic:obj.node.italic,leading:canvasText.font.pixelSize*obj.node.leading/100*1.15,align:obj.node.alignment,
                                    fill:canvasText.color.toString(),outline:obj.node.outline.toString(),stroke:obj.node.textStroke*obj.unit,wrap:!obj.node.autoText})
                            }
                        }
                        VS.Shape {
                            visible:obj.node.kind==="Text"&&panel.tool==="Shape"&&panel.selectedShape===index&&!obj.node.locked&&!panel.manualMerging
                            z:6
                            VS.ShapePath {
                                strokeColor:"#168aff";strokeWidth:1/panel.zoom;strokeStyle:VS.ShapePath.DashLine;fillColor:"transparent"
                                PathSvg {path:obj.curveRadius>0
                                    ? "M"+obj.curveOrigin+" "+obj.curveBaseline+" A"+obj.curveRadius+" "+obj.curveRadius+" 0 "+obj.curveLarge+" "+obj.curveSweep+" "+(obj.curveOrigin+obj.curveSpan)+" "+obj.curveBaseline
                                    : "M"+obj.curveOrigin+" "+obj.curveBaseline+" L"+(obj.curveOrigin+obj.curveSpan)+" "+obj.curveBaseline}
                            }
                            Rectangle {
                                objectName:"text-curve-handle"
                                x:obj.curveCenter.x-width/2;y:obj.curveCenter.y-height/2
                                width:12/panel.zoom;height:width;radius:width/2;color:"#168aff";border.color:"white";border.width:1/panel.zoom
                                MouseArea {
                                    anchors.fill:parent;anchors.margins:-5/panel.zoom;preventStealing:true;cursorShape:Qt.SizeAllCursor;hoverEnabled:true
                                    ToolTip.visible:containsMouse&&!pressed
                                    ToolTip.text:"Drag up/down to bend · left/right to change letter spacing"
                                    property string before:""
                                    property point start:Qt.point(0,0)
                                    property real startBend:0
                                    property real startTracking:0
                                    onPressed:function(m){before=panel.snapshot();start=mapToItem(obj,m.x,m.y);startBend=obj.node.textCurve;startTracking=obj.node.textTracking}
                                    onPositionChanged:function(m){
                                        if(!pressed)return
                                        const p=mapToItem(obj,m.x,m.y)
                                        panel.adjustTextCurve(index,startBend+(p.y-start.y)/obj.unit,startTracking+(p.x-start.x)/(12*obj.unit))
                                    }
                                    onReleased:{panel.fitPointText(index);panel.record(before)}
                                    onCanceled:panel.restore(JSON.parse(before),false)
                                    onDoubleClicked:{panel.change(index,"textCurve",0);panel.pickRevision++}
                                }
                            }
                        }
                        Loader {
                            id:inkMetrics
                            active:obj.node.kind==="Text"
                            sourceComponent:Item {
                                FontMetrics {id:labelMetrics;font:canvasText.font}
                                readonly property rect rect: {
                                    // Calling tightBoundingRect alone does not subscribe to font changes.
                                    const font = labelMetrics.font
                                    return labelMetrics.tightBoundingRect(canvasText.text)
                                }
                            }
                        }
                        readonly property rect textInkBounds: {
                            if(node.kind==="Path"&&!(node.crop||node.clipL||node.clipT||node.clipR||node.clipB)){
                                const g=Vector.bounds(Vector.read(node))
                                if(g)return Qt.rect(g.l*width,g.t*height,Math.max(.01,(g.r-g.l)*width),Math.max(.01,(g.b-g.t)*height))
                            }
                            if(curveText.item){
                                const bounds=curveText.item.inkBounds
                                if(bounds.width>0&&bounds.height>0){const e=2/panel.zoom;return Qt.rect(curveText.x+bounds.x-e,curveText.y+bounds.y-e,bounds.width+2*e,bounds.height+2*e)}
                            }
                            if(node.kind!=="Text"||node.paragraphText||!canvasText.text.trim().length||!inkMetrics.item)return Qt.rect(0,0,width,height)
                            const tm=inkMetrics.item.rect, narrow=canvasText.lineCount===1&&tm.width>0&&tm.height>0
                            const painted=node.autoText?canvasText.contentWidth:Math.min(canvasText.width,canvasText.contentWidth)
                            const dx=canvasText.horizontalAlignment===Text.AlignHCenter?(canvasText.width-painted)/2:canvasText.horizontalAlignment===Text.AlignRight?canvasText.width-painted:0
                            const dy=canvasText.verticalAlignment===Text.AlignVCenter?Math.max(0,(canvasText.height-canvasText.contentHeight)/2):0
                            const edge=1.5/panel.zoom+node.textStroke*unit/2
                            const x=canvasText.x+dx+(narrow?tm.x:0)
                            const y=canvasText.y+(narrow?canvasText.baselineOffset+tm.y:dy)
                            return Qt.rect(x-edge,y-edge,Math.max(1,narrow?tm.width:painted)+2*edge,Math.max(1,narrow?tm.height:(node.autoText?canvasText.contentHeight:Math.min(canvasText.height,canvasText.contentHeight)))+2*edge)
                        }
                        Repeater {
                            model:obj.node.kind==="Text"&&Math.abs(obj.bend)<.001&&obj.node.textStroke>0&&panel.editingTextUid!==obj.node.uid?16:0
                            delegate:Text {
                                required property int index
                                readonly property real angle:index*Math.PI/8
                                x:canvasText.x+Math.cos(angle)*obj.node.textStroke*obj.unit/2
                                y:canvasText.y+Math.sin(angle)*obj.node.textStroke*obj.unit/2
                                width:canvasText.width;height:canvasText.height
                                text:canvasText.text;textFormat:Text.PlainText
                                color:obj.node.outline; font:canvasText.font
                                lineHeight:canvasText.lineHeight;wrapMode:canvasText.wrapMode
                                verticalAlignment:canvasText.verticalAlignment;horizontalAlignment:canvasText.horizontalAlignment
                            }
                        }
                        VS.Shape {
                            id:overflowGuide
                            anchors.fill:parent
                            visible:obj.node.kind==="Text"&&obj.node.paragraphText&&canvasText.contentHeight>canvasText.height+.5
                            VS.ShapePath {
                                fillColor:"transparent";strokeColor:"#dc2626";strokeWidth:1/panel.zoom;joinStyle:VS.ShapePath.MiterJoin
                                PathSvg { path:"M0 0H"+overflowGuide.width+"V"+overflowGuide.height+"H0Z" }
                            }
                        }
                        Loader {
                            anchors.fill:parent;z:5
                            active:obj.node.kind==="Text"&&obj.node.uid===panel.editingTextUid
                            sourceComponent:TextEdit {
                                objectName:"canvasInlineTextEditor"
                                property bool ready:false
                                padding:canvasText.anchors.margins
                                leftPadding:canvasText.anchors.leftMargin;rightPadding:canvasText.anchors.rightMargin
                                color:obj.node.tint; font:canvasText.font; textFormat:TextEdit.PlainText
                                wrapMode:obj.node.autoText?TextEdit.NoWrap:TextEdit.Wrap
                                horizontalAlignment:canvasText.horizontalAlignment;verticalAlignment:canvasText.verticalAlignment
                                selectByMouse:true;persistentSelection:true;clip:true
                                VS.Shape {
                                    id:haloGuide
                                    anchors.fill:parent;anchors.margins:-2/panel.zoom;z:-1
                                    VS.ShapePath {
                                        fillColor:"transparent";strokeColor:"#168aff";strokeWidth:1/panel.zoom;joinStyle:VS.ShapePath.MiterJoin
                                        PathSvg { path:"M0 0H"+haloGuide.width+"V"+haloGuide.height+"H0Z" }
                                    }
                                }
                                Component.onCompleted:{
                                    text=obj.node.caption;ready=true;forceActiveFocus()
                                    const start=panel.textCaretStart,end=panel.textCaretEnd
                                    if(start){
                                        const a=mapFromItem(design,start.x,start.y),pa=positionAt(a.x,a.y)
                                        if(end){const b=mapFromItem(design,end.x,end.y);select(pa,positionAt(b.x,b.y))}else cursorPosition=pa
                                    }else if(panel.textSelectAll)selectAll();else cursorPosition=length
                                }
                                onTextChanged:if(ready)panel.previewTextEdit(obj.node.uid,text)
                                onActiveFocusChanged:if(ready&&!activeFocus&&panel.editingTextUid===obj.node.uid)panel.finishTextEdit(false)
                                Keys.onEscapePressed:function(event){event.accepted=true;panel.finishTextEdit(true)}
                                Keys.onReturnPressed:function(event){if(event.modifiers&Qt.ControlModifier){event.accepted=true;panel.finishTextEdit(false)}else event.accepted=false}
                                Keys.onEnterPressed:function(event){if(event.modifiers&Qt.ControlModifier){event.accepted=true;panel.finishTextEdit(false)}else event.accepted=false}
                                Accessible.name:"Edit canvas text"
                            }
                        }
                        readonly property var nodeOverlay: panel.tool === "Shape" && panel.selectedShape === index &&
                            ["Path","Rectangle","Ellipse","Polygon","Section"].includes(node.kind)
                            ? Vector.convert(style, node.sw*panel.gridSpec.w, node.sh*panel.gridSpec.h) : null
                        // R4/R10: chrome reads the post-crop visible rect —
                        // when the shape is cropped the dashed outline is the
                        // crop rectangle itself (bbox == crop rect, no
                        // rounded-corner deviation); the source path is only
                        // drawn while the whole shape is visible.
                        readonly property var overlayBox: CropBounds.visibleRect(node, width, height)
                        readonly property bool overlayClipped: overlayBox.l>0 || overlayBox.t>0 || overlayBox.r<width || overlayBox.b<height
                        VS.Shape {
                            id:cornerGuide
                            anchors.fill:parent
                            visible:!!obj.nodeOverlay && !obj.overlayClipped && obj.node.corner>0 && Vector.canRoundRectangle(obj.style,obj.node.sw*panel.gridSpec.w,obj.node.sh*panel.gridSpec.h)
                            VS.ShapePath {
                                fillColor:"transparent"
                                strokeColor:panel.showPaper?"#303030":"#aab5c6"
                                strokeWidth:1/panel.zoom
                                joinStyle:VS.ShapePath.MiterJoin
                                PathSvg { path:"M0 0H"+cornerGuide.width+"V"+cornerGuide.height+"H0Z" }
                            }
                        }
                        VS.Shape {
                            anchors.fill:parent;visible:!!obj.nodeOverlay
                            VS.ShapePath {
                                fillColor:"transparent";strokeColor:"#168aff";strokeWidth:1.25/panel.zoom
                                strokeStyle:VS.ShapePath.DashLine;dashPattern:[4,4]
                                capStyle:VS.ShapePath.FlatCap
                                PathSvg {path:{
                                    if(!obj.nodeOverlay)return ""
                                    if(!obj.overlayClipped)return Vector.svgData(obj.nodeOverlay,obj.width,obj.height)
                                    const v=obj.overlayBox
                                    return "M"+v.l+" "+v.t+" L"+v.r+" "+v.t+" L"+v.r+" "+v.b+" L"+v.l+" "+v.b+" Z"
                                }}
                            }
                        }
                        Repeater {
                            model: !obj.nodeOverlay ? [] : (obj.overlayClipped ? obj.nodeOverlay.nodes.filter(function(n){
                                const v=obj.overlayBox, x=n.x*obj.width, y=n.y*obj.height
                                return x>=v.l && x<=v.r && y>=v.t && y<=v.b
                            }) : obj.nodeOverlay.nodes)
                            delegate: Rectangle {
                                id:anchorMarker
                                required property var modelData
                                required property int index
                                readonly property bool picked:panel.selectedNodes.includes(index)
                                width:6/panel.zoom; height:width
                                color:picked?"#168aff":"#151515";border.color:"white";border.width:1/panel.zoom
                                x:modelData.x*obj.width-width/2;y:modelData.y*obj.height-height/2
                                Repeater {
                                    model: anchorMarker.picked ? [anchorMarker.modelData.incoming,anchorMarker.modelData.outgoing].filter(function(h){return !!h}) : []
                                    delegate: Item {
                                        required property var modelData
                                        readonly property real ax:anchorMarker.width/2
                                        readonly property real ay:anchorMarker.height/2
                                        readonly property real hx:modelData.x*obj.width-anchorMarker.x
                                        readonly property real hy:modelData.y*obj.height-anchorMarker.y
                                        x:ax;y:ay-height/2;height:1/panel.zoom
                                        width:Math.hypot(hx-ax,hy-ay)
                                        transformOrigin:Item.Left
                                        rotation:Math.atan2(hy-ay,hx-ax)*180/Math.PI
                                        Rectangle{anchors.fill:parent;color:"#ffbe56"}
                                    }
                                }
                                Repeater {
                                    model: anchorMarker.picked ? [anchorMarker.modelData.incoming,anchorMarker.modelData.outgoing].filter(function(h){return !!h}) : []
                                    delegate: Rectangle {
                                        required property var modelData
                                        width:8/panel.zoom;height:width;radius:width/2;color:"#ffbe56";border.color:"#945d0b"
                                        x:modelData.x*obj.width-anchorMarker.x-width/2;y:modelData.y*obj.height-anchorMarker.y-height/2
                                    }
                                }
                            }
                        }
                        Item {
                            id:objectSelection
                            objectName:"object-selection"
                            x:obj.selectionBox.l;y:obj.selectionBox.t
                            width:Math.max(0,obj.selectionBox.r-obj.selectionBox.l);height:Math.max(0,obj.selectionBox.b-obj.selectionBox.t)
                            visible:panel.tool!=="Shape" && panel.editingTextUid!==obj.node.uid && (panel.selectedShape===index || panel.selection.includes(index))
                            readonly property real edge: 1/panel.zoom
                            readonly property color edgeColor:panel.tool==="Select"?(panel.showPaper?"#242424":"#d3d3d3"):"#168aff"
                            Rectangle {anchors.top:parent.top; width:parent.width;height:objectSelection.edge;color:objectSelection.edgeColor}
                            Rectangle {anchors.bottom:parent.bottom; width:parent.width;height:objectSelection.edge;color:objectSelection.edgeColor}
                            Rectangle {anchors.left:parent.left; height:parent.height;width:objectSelection.edge;color:objectSelection.edgeColor}
                            Rectangle {anchors.right:parent.right; height:parent.height;width:objectSelection.edge;color:objectSelection.edgeColor}
                            Repeater {
                                model: panel.tool==="Select" && obj.node.kind!=="Text" ? [[0,0],[1,0],[1,1],[0,1]] : []
                                delegate: Rectangle {
                                    required property var modelData
                                    objectName:"object-corner-marker"
                                    width:4/panel.zoom; height:width
                                    x:objectSelection.width*modelData[0]-width/2; y:objectSelection.height*modelData[1]-height/2
                                    color:"white"; border.color:"#232323"; border.width:1/panel.zoom
                                }
                            }

                        }
                    }
                }
                DropArea {
                    anchors.fill:parent;keys:["library-icon","motion-preset","ui-template"]
                    enabled:!panel.responsivePreview
                    onDropped:function(drop){
                        if(!drop.source)return
                        if(drop.source.templateKey)panel.addTemplate(drop.source.templateKey,drop.x/width,drop.y/height)
                        else if(drop.source.assetGeometry)panel.addIcon(drop.source.assetName,drop.source.assetGeometry,drop.x/width,drop.y/height)
                        else if(drop.source.presetName){const hits=design.pickHits(drop.x,drop.y);panel.applyMotionPreset(drop.source.presetName,hits.length?hits[0]:-1)}
                        else return
                        drop.acceptProposedAction()
                    }
                }
                function objectPolygon(i){
                    const item=renderedObjects.itemAt(i)
                    if(!item)return []
                    const b=item.textInkBounds
                    return [[b.x,b.y],[b.x+b.width,b.y],[b.x+b.width,b.y+b.height],[b.x,b.y+b.height]].map(function(p){
                        const pt=item.mapToItem(design,p[0],p[1]);return [pt.x/design.width,pt.y/design.height]
                    })
                }
                function pickArea(area,touched){
                    const matches=new Map()
                    for(let i=0;i<shapes.count;i++){
                        const o=shapes.get(i);if(o.kind==="Group"||o.hidden||o.locked||o.canvasHidden)continue
                        const root=panel.groupRoot(i), g=shapes.get(root);if(g.locked||g.hidden)continue
                        const poly=objectPolygon(i);if(!poly.length)continue
                        const hit=Gesture.polygonPick(area,poly,touched)
                        matches.set(root,matches.has(root)?(touched?matches.get(root)||hit:matches.get(root)&&hit):hit)
                    }
                    const found=[];matches.forEach(function(hit,idx){if(hit)found.push(idx)});return found
                }
                function iconPathLayers(index,o,parts) {
                    const item=renderedObjects.itemAt(index)
                    if(!item)return []
                    const size=Math.min(item.width,item.height), offsetX=(item.width-size)/2,offsetY=(item.height-size)/2
                    const iconSizePx=size/design.width*panel.gridSpec.w
                    function mapped(p){
                        if(!p)return null
                        const world=item.mapToItem(design,offsetX+p.x*size,offsetY+p.y*size)
                        return {x:world.x/design.width,y:world.y/design.height}
                    }
                    return parts.map(function(part,i){
                        const v=part.vector
                        v.nodes=v.nodes.map(function(n){const p=mapped(n);return {x:p.x,y:p.y,incoming:mapped(n.incoming),outgoing:mapped(n.outgoing),type:n.type}})
                        const path=Object.assign({},o,{kind:"Path",label:(o.label||"Icon")+" · path "+(i+1),sx:0,sy:0,sw:1,sh:1,
                            angle:0,skew:0,skewY:0,flipX:false,flipY:false,corner:0,assetSvg:"",assetName:"",semantic:"Auto",templateNode:false,
                            uiType:"",uiLabel:"",uiFill:"",companionUid:"",closed:v.closed,vector:JSON.stringify(v),fill:part.filled&&o.stroke>0?"Solid":"None",
                            outline:o.tint,stroke:o.stroke*iconSizePx/24,crop:0,clipL:0,clipR:0,clipT:0,clipB:0})
                        return Object.assign(path,Vector.fitBox(path)||{})
                    })
                }
                function absoluteVector(o,item) {
                    const w=panel.gridSpec.w,h=panel.contentHeightPx, v=Vector.convert(o,o.sw*w,o.sh*h)
                    const commands=Vector.commands(v).map(function(op){
                        const mapped=[op[0]]
                        for(let j=1;j<op.length;j+=2){const p=item.mapToItem(design,op[j]*item.width,op[j+1]*item.height);mapped.push(p.x/design.width*w,p.y/design.height*h)}
                        return mapped
                    })
                    return commands.some(op=>op.slice(1).some(value=>!Number.isFinite(value)))?null:{closed:v.closed,commands:commands}
                }
                function mergeGeometry(index,o) {
                    const item=renderedObjects.itemAt(index), v=item?absoluteVector(o,item):null
                    if(v)v.stroke=o.stroke
                    return v
                }
                function segmentVector(commands,g,w,h,closed) {
                    const nodes=[]
                    const point=(x,y)=>({x:(x/w-g.sx)/g.sw,y:(y/h-g.sy)/g.sh})
                    for(let i=0;i<commands.length;i++) {
                        const op=commands[i], p=point(op[op.length-2],op[op.length-1])
                        const finalJoin=closed&&i===commands.length-1
                        const node=finalJoin?nodes[0]:{x:p.x,y:p.y,type:"corner",incoming:null,outgoing:null}
                        if(op[0]==="C") {
                            nodes[nodes.length-1].outgoing=point(op[1],op[2])
                            node.incoming=point(op[3],op[4])
                        }
                        if(!finalJoin)nodes.push(node)
                    }
                    return nodes.length>1?JSON.stringify({closed:!!closed,nodes:nodes}):""
                }
                // R8: one scene per content version — prewarmed on VSD activation,
                // queried on hover and press. The key is the scene's full input
                // state: snapshot() (nodes + page height/width) plus layoutMode
                // (frameWidth when framePreset is unset) and the between-nodes
                // mode — so every mutation path rebuilds exactly once and hover
                // never pays the rebuild.
                property var segmentCache: SegmentCache.create()
                function segmentSceneKey(){ return panel.snapshot()+"|"+panel.layoutMode+"|"+(panel.segmentBetweenNodes?1:0) }
                function segmentSceneCached(){ return SegmentCache.get(segmentCache, segmentSceneKey(), segmentScene) }
                function prewarmSegmentScene(){ segmentSceneCached() }
                function dropSegmentScene(){ SegmentCache.drop(segmentCache) }
                function segmentScene() {
                    const all=panel.nodes(), layers=[],icons=new Map(),partsByKey=new Map()
                    let key=all.length
                    const w=panel.gridSpec.w,h=panel.contentHeightPx
                    const parents=new Set(all.map(o=>o.parentUid).filter(Boolean)), byUid=new Map(all.map(o=>[o.uid,o]))
                    for(let i=0;i<all.length;i++) {
                        const o=all[i],item=renderedObjects.itemAt(i)
                        if(!item||o.hidden||o.canvasHidden||o.crop||o.clipL||o.clipT||o.clipR||o.clipB||!["Rectangle","Section","Ellipse","Polygon","Path","Frame","Icon"].includes(o.kind))continue
                        let editable=!o.locked&&!parents.has(o.uid), hidden=false
                        for(let uid=o.groupUid,j=0;uid&&j<all.length;j++) {
                            const g=byUid.get(uid);if(!g)break
                            if(g.hidden||g.canvasHidden){hidden=true;break}
                            if(g.locked)editable=false
                            uid=g.groupUid
                        }
                        if(hidden)continue
                        if(o.kind==="Icon") {
                            if(!o.stroke)continue
                            const parts=iconPathLayers(i,o,JSON.parse(assetBackend.editableContours(o.assetSvg)))
                            const ids=[]
                            for(const path of parts){
                                const id=key++,v=Vector.read(path)
                                const commands=Vector.commands(v).map(op=>[op[0]].concat(op.slice(1).map((v,j)=>j%2?(path.sy+v*path.sh)*h:(path.sx+v*path.sw)*w)))
                                layers.push({index:id,closed:v.closed,commands:commands,editable:editable,stroke:path.stroke})
                                ids.push(id);partsByKey.set(id,{index:i,path:path})
                            }
                            icons.set(i,ids);continue
                        }
                        const v=absoluteVector(o,item);if(v)layers.push({index:i,closed:v.closed,commands:v.commands,editable:editable,stroke:o.stroke})
                    }
                    return {payload:JSON.stringify({objects:layers,between_nodes:panel.segmentBetweenNodes}),icons:icons,parts:partsByKey}
                }
                function segmentQuery(x,y,drag,free,apply) {
                    const w=panel.gridSpec.w,h=panel.contentHeightPx
                    const gesture=panel.segmentGesture
                    if(apply&&gesture&&panel.snapshot()!==segmentPointer.beforeEdit){panel.segmentStatus="Page changed — drag again to trim";return}
                    const scene=gesture?gesture.scene:segmentSceneCached()
                    const request={point:[x*w,y*h],tolerance:7*w/(design.width*panel.zoom),apply:apply}
                    if(drag&&free)request.trace=segmentPointer.samples.concat([[x,y]]).map(p=>[p[0]*w,p[1]*h])
                    else if(drag)request.region=[Math.min(segmentPointer.startX,x)*w,Math.min(segmentPointer.startY,y)*h,Math.max(segmentPointer.startX,x)*w,Math.max(segmentPointer.startY,y)*h]
                    // As long as the pointer is still over the previewed box,
                    // commit those exact interval IDs instead of hit-testing twice.
                    if(apply&&drag&&gesture&&gesture.targets!==null&&Math.hypot((x-gesture.x)*width,(y-gesture.y)*height)*panel.zoom<=3)
                        request.targets=gesture.targets
                    const result=JSON.parse(pickController.segments(scene.payload,JSON.stringify(request)))
                    if(!apply){
                        panel.segmentPreview=result.paths.map(path=>path.map(p=>[p[0]/w,p[1]/h]))
                        if(drag&&gesture){gesture.targets=result.targets;gesture.x=x;gesture.y=y}
                        return
                    }
                    const all=panel.nodes()
                    if(!result.edits.length){panel.segmentStatus=panel.segmentBetweenNodes?"No outline hit — drag across a visible edge":"No bounded segment hit — use Nodes + intersections for separate outlines";return}
                    panel.segmentStatus="Removed "+result.paths.length+(result.paths.length===1?" segment":" segments")
                    const used=new Set(all.map(o=>o.uid)), updates=new Map(), iconEdits=new Map()
                    function trimmedLayers(o,edit){
                        return edit.pieces.map(function(piece,k){
                            const g=Gesture.path(piece.map(p=>[p[0]/w,p[1]/h]),false)
                            const n=Object.assign({},o,g,{kind:"Path",vector:segmentVector(edit.curves[k],g,w,h),angle:0,skew:0,skewY:0,flipX:false,flipY:false,corner:0,fill:"None"})
                            if(!n.stroke){n.stroke=1;n.outline=o.tint}
                            return Object.assign(n,Vector.fitBox(n)||{})
                        })
                    }
                    for(const edit of result.edits){
                        const part=scene.parts.get(edit.index)
                        if(!part)updates.set(edit.index,trimmedLayers(all[edit.index],edit))
                        else {
                            if(!iconEdits.has(part.index))iconEdits.set(part.index,new Map())
                            iconEdits.get(part.index).set(edit.index,trimmedLayers(part.path,edit))
                        }
                    }
                    for(const [index,edits] of iconEdits){
                        let layers=[]
                        for(const id of scene.icons.get(index))layers=layers.concat(edits.has(id)?edits.get(id):[scene.parts.get(id).path])
                        updates.set(index,layers)
                    }
                    for(const index of Array.from(updates.keys()).sort((a,b)=>b-a)) {
                        const layers=updates.get(index)
                        shapes.remove(index)
                        for(let k=0;k<layers.length;k++) {
                            let uid=all[index].uid
                            if(k){do{uid="node-"+(++panel.serial)}while(used.has(uid));used.add(uid)}
                            shapes.insert(index+k,Tools.copy(Object.assign(layers[k],{uid:uid})))
                        }
                    }
                    panel.selection=[];panel.selectedShape=-1;panel.selectedNodes=[];panel.pickPivot=null;panel.pickRevision++
                }
                function pickHits(x,y,includeGroups) {
                    let hits=[]
                    for(let i=shapes.count-1;i>=0;--i) {
                        const o=shapes.get(i), item=renderedObjects.itemAt(i)
                        if(o.locked||o.hidden||o.canvasHidden||o.kind==="Group"||!item)continue
                        const p=item.mapFromItem(design,x,y), tolerance=(o.kind==="Text"?5:2)/panel.zoom
                        const box=item.textInkBounds
                        if(p.x < box.x-tolerance || p.x > box.x+box.width+tolerance || p.y < box.y-tolerance || p.y > box.y+box.height+tolerance)continue
                        if(o.kind==="Design Section"&&Math.min(p.x,item.width-p.x,p.y,item.height-p.y)>8/panel.zoom)continue
                        const target=includeGroups?panel.groupRoot(i):i
                        if(!hits.includes(target)&&!shapes.get(target).locked&&!shapes.get(target).hidden)hits.push(target)
                    }
                    return hits
                }
                MouseArea {
                    anchors.fill: parent
                    enabled: navigation.visible && panel.tool !== "Hand" && panel.tool !== "Virtual Segment Delete"
                    hoverEnabled: panel.tool==="Pen"
                    onExited: if(panel.tool==="Pen") panel.penHover=null
                    cursorShape: panel.tool==="Text"?Qt.IBeamCursor:panel.tool === "Select" ? Qt.ArrowCursor : Qt.CrossCursor
                    property real startX
                    property real startY
                    property real originX
                    property real originY
                    property real originalW
                    property real originalH
                    property real originalAngle
                    id: pointer
                    property string beforeEdit
                    property var samples: []
                    property var moving: []
                    property var activeBox: null
                    property int textTarget:-1
                    property int textHost:-1
                    property bool marqueeStart:false
                    property var marqueePrior:[]
                    property int eraserArmed:-1
                    property bool eraserCanceled:false
                    property int shapeIndex: -1
                    property string shapeMode: ""
                    property var shapeBox: null
                    property var radiusAnchor: null
                    property point shapeTextStart:Qt.point(0,0)
                    property bool shapeTextTracking:false
                    // B3 (Step 26): the edit path is flip-aware — the press point
                    // is mapped into the UNFLIPPED local space (the renderer's flip
                    // transform mirrors it back), so handles, node grabs, drags and
                    // add-point all land where the cursor is.
                    function localShape(x,y) {
                        let lx=(x-shapeBox.sx)/shapeBox.sw, ly=(y-shapeBox.sy)/shapeBox.sh
                        if(shapeBox.flipX)lx=1-lx
                        if(shapeBox.flipY)ly=1-ly
                        return [lx,ly]
                    }
                    function startShape(mouse) {
                        shapeIndex=-1; shapeMode="";shapeBox=null;radiusAnchor=null;shapeTextTracking=false
                        let overText=design.pickHits(mouse.x,mouse.y,false).find(i=>shapes.get(i).kind==="Text")
                        const current=panel.selectedShape, item=current>=0?renderedObjects.itemAt(current):null
                        if(item&&shapes.get(current).kind==="Text"&&!shapes.get(current).locked){
                            const p=item.mapToItem(design,item.curveCenter.x,item.curveCenter.y)
                            if(Math.hypot(mouse.x-p.x,mouse.y-p.y)*panel.zoom<=12){overText=current;shapeTextTracking=true}
                        }
                        if(overText!==undefined){
                            panel.selectedShape=overText;panel.selection=[overText];panel.selectedNodes=[]
                            shapeIndex=overText;shapeBox=Tools.copy(shapes.get(overText));shapeMode="text-curve"
                            shapeTextStart=renderedObjects.itemAt(overText).mapFromItem(design,mouse.x,mouse.y)
                            return
                        }
                        // B3 (Step 26): Shape press hit-tests the cursor first and
                        // selects what it lands on (click-to-edit without Pick).
                        // Press on the current selection edits it; press on empty
                        // space with a valid selection keeps the marquee-against-
                        // selection behaviour; without a valid selection the topmost
                        // hit is selected exactly as before.
                        let hit=-1
                        for(let i=shapes.count-1;i>=0;i--){const o=shapes.get(i);if(!o.locked&&!o.hidden&&(o.kind!=="Design Section"||Math.min(Math.abs(startX-o.sx)*width,Math.abs(startX-o.sx-o.sw)*width,Math.abs(startY-o.sy)*height,Math.abs(startY-o.sy-o.sh)*height)<8/panel.zoom)&&startX>=o.sx&&startX<=o.sx+o.sw&&startY>=o.sy&&startY<=o.sy+o.sh){hit=i;break}}
                        let idx=panel.selectedShape
                        const valid=idx>=0&&!shapes.get(idx).locked&&!shapes.get(idx).hidden
                        if(hit>=0&&hit!==idx){
                            idx=hit
                            panel.selectedShape=hit;panel.selection=[hit];panel.selectedNodes=[]
                        } else if(!valid){
                            if(hit<0)return
                            idx=hit
                            panel.selectedShape=hit;panel.selection=[hit];panel.selectedNodes=[]
                        }
                        const o=Tools.copy(shapes.get(idx))
                        // B3 (Step 26): flipX/flipY dropped from this guard — the
                        // edit path is flip-aware via localShape (probe-verified).
                        // angle/skew/skewY stay guarded (out of scope, pinned).
                        if(o.angle||o.skew||o.skewY||!["Path","Rectangle","Ellipse","Polygon","Section"].includes(o.kind))return
                        shapeBox=o;shapeIndex=idx
                        const pt=localShape(startX,startY)
                        const v=Vector.convert(o,o.sw*panel.gridSpec.w,o.sh*panel.gridSpec.h)
                        if(!(mouse.modifiers & Qt.AltModifier) && Vector.canRoundRectangle(o,o.sw*panel.gridSpec.w,o.sh*panel.gridSpec.h)) {
                            let best=9/panel.zoom
                            for(const anchor of v.nodes) {
                                const d=Math.hypot((anchor.x-pt[0])*o.sw*width,(anchor.y-pt[1])*o.sh*height)
                                if(d<=best){best=d;radiusAnchor=anchor}
                            }
                            if(radiusAnchor){shapeMode="round-corner";panel.selectedNodes=[];return}
                        }
                        const data=JSON.parse(shapeController.begin(JSON.stringify(v),JSON.stringify(panel.selectedNodes),pt[0],pt[1],o.sw*width,o.sh*height,9/panel.zoom,!!(mouse.modifiers&Qt.ShiftModifier)))
                        shapeMode=data.mode;panel.selectedNodes=o.kind==="Path"?data.selected:[]
                    }
                    onDoubleClicked: function(mouse) {
                        if(panel.tool==="Select"){
                            textPickDelay.stop();const hits=design.pickHits(mouse.x,mouse.y,false);if(hits.length&&shapes.get(hits[0]).kind==="Text"){panel.beginTextEdit(hits[0],false);return}
                        }
                        if(panel.tool==="Crop"&&panel.pendingCrop){panel.applyCrop();return}
                        if(panel.tool!=="Shape")return
                        if(!shapeBox) {startX=mouse.x/width;startY=mouse.y/height;startShape(mouse)}
                        if(!shapeBox||shapeIndex<0||shapeMode==="round-corner"||shapeMode==="text-curve")return
                        const pt=localShape(mouse.x/width,mouse.y/height), before=panel.snapshot()
                        const data=JSON.parse(shapeController.doubleClick(pt[0],pt[1]))
                        if(shapeMode==="segment" || shapeBox.kind==="Path") {
                            shapes.set(shapeIndex,{kind:"Path",closed:data.vector.closed,vector:JSON.stringify(data.vector)})
                            panel.fitVectorBox(shapeIndex)
                            panel.selectedNodes=data.selected;panel.record(before)
                        }
                        shapeBox=null;shapeIndex=-1;shapeMode=""
                        beforeEdit=panel.snapshot()  // trailing release must not add a second undo entry
                    }
                    Timer {
                        id:textPickDelay;interval:400;repeat:false
                        property int target:-1
                        onTriggered:if(panel.tool==="Select"&&!panel.editingTextUid&&panel.selectedShape===target)pointer.transformMode=!pointer.transformMode
                    }
                    property bool transformMode: false
                    property bool wasSelected: false
                    property bool moved: false
                    property bool pendingCreate: false // R6: generic creator armed at press, spawns on threshold crossing
                    function rectanglePoint(mouse) {
                        const centered=!!(mouse.modifiers&Qt.ShiftModifier),square=!!(mouse.modifiers&Qt.ControlModifier)
                        const snap=panel.tool==="Rectangle"&&panel.snapEnabled&&!centered&&!square
                        const targets=snap&&panel.objectGuides?panel.alignmentTargets([]):null
                        const mx=mouse.x/width,my=mouse.y/height
                        const sx=targets?Drawing.smartSnap(mx,0,targets.x,6/(width*panel.zoom)):{guide:-1}
                        const sy=targets?Drawing.smartSnap(my,0,targets.y,6/(height*panel.zoom)):{guide:-1}
                        panel.guideX=sx.guide;panel.guideY=sy.guide
                        return [snap?(sx.guide>=0?sx.guide:Drawing.nearest(mx,panel.gridSpec.x))*width:mouse.x,
                                snap?(sy.guide>=0?sy.guide:Drawing.nearest(my,panel.gridSpec.y))*height:mouse.y,centered,square]
                    }
                    function isRectangle() { return panel.tool==="Rectangle" }
                    onReleased: function(mouse) {
                        panel.guideX=-1;panel.guideY=-1
                        const ex=mouse.x/width, ey=mouse.y/height
                        const tool=panel.tool
                        if(isRectangle()) {
                            const pt=rectanglePoint(mouse), result=JSON.parse(rectangleController.release(pt[0],pt[1],pt[2],pt[3]));panel.rectangleStage=result.stage
                            panel.rectangleDraft=result.stage ? JSON.parse(rectangleController.preview(pt[0],pt[1],pt[2],pt[3])) : null
                            if(result.rect) {
                                const r=result.rect, boxW=r.w/width*panel.gridSpec.w,boxH=r.h/height*panel.gridSpec.h
                                // Keep the normal CSS rectangle parametrically editable unless raw nodes are requested.
                                const usePath=panel.rectangleAsPath
                                shapes.append(Tools.copy({uid:"node-"+(++panel.serial),label:tool,kind:usePath?"Path":"Rectangle",
                                    sx:r.x/width,sy:r.y/height,sw:r.w/width,sh:r.h/height,angle:r.angle,
                                    vector:usePath?rectangleController.vector(boxW,boxH,panel.rectangleRadius):"",closed:true,
                                    corner:panel.rectangleRadius,tint:panel.ink.toString(),caption:"",padding:0}))
                                panel.selection=[];panel.selectedShape=shapes.count-1
                            }
                        } else if(tool==="Text") {
                            if(textTarget>=0)panel.beginTextEdit(textTarget,false,Qt.point(startX*width,startY*height),moved?Qt.point(mouse.x,mouse.y):null)
                            else if(!moved&&textHost>=0){const box=panel.shapeTextFrame(textHost);panel.newText(startX,startY,box,box?box.host:"")}
                            else panel.newText(startX,startY,activeBox) // Step 24: click spawns auto-width text; a drag passes its box in activeBox
                            activeBox=null;return
                        } else if(tool==="Shape" && shapeMode==="text-curve") {
                            if(moved&&shapeTextTracking)panel.fitPointText(shapeIndex)
                            shapeMode=""
                        } else if(tool==="Shape" && shapeMode==="round-corner") {
                            panel.fitVectorBox(shapeIndex)
                            shapeMode="";radiusAnchor=null
                        } else if(tool==="Shape" && shapeBox && shapeIndex>=0) {
                            const pt=localShape(ex,ey)
                            const nodes=JSON.parse(shapeController.end(pt[0],pt[1]))
                            if(shapes.get(shapeIndex).kind==="Path")panel.selectedNodes=nodes
                            if(shapeMode==="marquee" && moved && nodes.length && shapeBox.kind!=="Path") {
                                const v=Vector.convert(shapeBox,shapeBox.sw*panel.gridSpec.w,shapeBox.sh*panel.gridSpec.h)
                                shapes.set(shapeIndex,{kind:"Path",closed:v.closed,vector:JSON.stringify(v)});panel.selectedNodes=nodes
                            }
                            panel.fitVectorBox(shapeIndex)
                        }
                        // B5 (Step 26): pen points are strict polylines — the
                        // concat below stores zero handles regardless of
                        // press→release jitter (that delta fed vector.js read()
                        // symmetrical handles → C curves); the snapped px/py
                        // position is kept.
                        else if(tool==="Pen") {
                            if(panel.penPoints.length>2 && Math.hypot((startX-panel.penPoints[0][0])*width,(startY-panel.penPoints[0][1])*height)<10) panel.finishPen(true)
                            else {
                                let px=startX,py=startY
                                if(panel.penPoints.length){
                                    const base=panel.penPoints[panel.penPoints.length-1]
                                    const snapped=AngleSnap.angleSnap(startX,startY,base[0],base[1],width,height,Math.PI/4,!!(mouse.modifiers&Qt.ShiftModifier))
                                    px=snapped[0];py=snapped[1]
                                }
                                panel.penPoints=panel.penPoints.concat([[px,py,0,0]])
                            }
                        } else if(tool==="Crop" && activeBox && panel.selectedShape>=0) {
                            panel.pendingCrop=Object.assign({},activeBox,{mode:"In"})
                        } else if(tool==="Zoom") {
                            if(activeBox){
                                // T11 out mode: fixed step anchored at the viewport
                                // center — the box carries no size information
                                // (owner ruling); the canvas stays centered.
                                if(panel.zoomModeIn)panel.zoomToBox(activeBox,false)
                                else panel.zoomAt(0.8,viewport.width/2,viewport.height/2)
                            }
                            else {
                                const pt=design.mapToItem(viewport,mouse.x,mouse.y)
                                const alt=!!(mouse.modifiers&Qt.AltModifier)
                                // Click factor = opposite of the active mode for Alt;
                                // default In without Alt is byte-current ×1.25.
                                panel.zoomAt(panel.zoomModeIn?(alt?0.8:1.25):(alt?1.25:0.8),pt.x,pt.y)
                            }
                        } else if(tool==="Eraser") {
                            // T9 drag-sweep: box over shapes erases every touched root in one
                            // record; a plain click (<3px, no box) deletes the press-armed hit.
                            if(!eraserCanceled){
                                if(moved&&activeBox){
                                    const hits=design.pickArea(Gesture.rectPolygon(activeBox),true)
                                    if(hits.length){panel.selection=hits;panel.selectedShape=hits[hits.length-1];panel.erase()}
                                }else if(eraserArmed>=0){panel.selection=[];panel.selectedShape=eraserArmed;panel.erase()}
                            }
                        } else if(tool==="Select" && marqueeStart && moved) {
                            const area=panel.freehandPick?samples.concat([[ex,ey]]):activeBox?Gesture.rectPolygon(activeBox):[]
                            let hits=(mouse.modifiers&Qt.ShiftModifier)?marqueePrior.slice():[]
                            if(area.length>=3)for(const i of design.pickArea(area,!!(mouse.modifiers&Qt.AltModifier)))if(!hits.includes(i))hits.push(i)
                            panel.selection=hits;panel.selectedShape=hits.length?hits[hits.length-1]:-1
                        } else if(tool==="Select" && wasSelected && !moved && panel.selectedShape>=0 && !(mouse.modifiers&Qt.ShiftModifier)) {
                            if(shapes.get(panel.selectedShape).kind==="Text") {textPickDelay.target=panel.selectedShape;textPickDelay.restart()}
                            else transformMode=!transformMode
                        }
                    activeBox=null;marqueeStart=false;panel.guideX=-1;panel.guideY=-1;eraserArmed=-1;eraserCanceled=false
                    if(tool!=="Eraser")panel.record(beforeEdit)
                    }
                    onCanceled: { panel.guideX=-1;panel.guideY=-1; if(isRectangle())panel.cancelRectangle(); activeBox=null;marqueeStart=false;eraserArmed=-1;eraserCanceled=false; if (panel.tool !== "Eraser" && beforeEdit) panel.restore(JSON.parse(beforeEdit),false) }
                    onPressed: function(mouse) {
                        if(panel.editingTextUid)panel.finishTextEdit(false)
                        beforeEdit = panel.snapshot()
                        startX = mouse.x / width; startY = mouse.y / height
                        moved=false; activeBox=null; samples=[[startX,startY]]; moving=[];marqueeStart=false;wasSelected=false;pendingCreate=false;eraserArmed=-1;eraserCanceled=false
                        marqueePrior=panel.selectionRoots().slice()
                        const tool=panel.tool
                        if(isRectangle()) {
                            const pt=rectanglePoint(mouse);rectangleController.press(pt[0],pt[1],false)
                            if(!panel.rectangleStage)panel.rectangleStage=1
                            panel.rectangleDraft=JSON.parse(rectangleController.preview(pt[0],pt[1],pt[2],pt[3]));return
                        }
                        if(tool==="Text"){
                            const hits=design.pickHits(mouse.x,mouse.y,false)
                            textTarget=hits.length&&shapes.get(hits[0]).kind==="Text"?hits[0]:-1
                            textHost=textTarget<0&&hits.length&&panel.shapeTextFrame(hits[0])?hits[0]:-1
                            return
                        }
                        if(tool==="Crop"){
                            // Step 30 (B2 crop): the crop target resolves on
                            // press — hit-test the cursor topmost (same bbox
                            // loop as the B3 Shape hit-switch) and switch
                            // selection BEFORE the drag begins, so no
                            // Pick-first is needed: you crop what you press
                            // over. Empty press keeps any existing selection
                            // (current behaviour); empty press without a
                            // selection stays targetless (release gate
                            // `selectedShape>=0` unchanged — it now passes
                            // because the press resolved the target).
                            let hit=-1
                            for(let i=shapes.count-1;i>=0;i--){const o=shapes.get(i);if(!o.locked&&!o.hidden&&(o.kind!=="Design Section"||Math.min(Math.abs(startX-o.sx)*width,Math.abs(startX-o.sx-o.sw)*width,Math.abs(startY-o.sy)*height,Math.abs(startY-o.sy-o.sh)*height)<8/panel.zoom)&&startX>=o.sx&&startX<=o.sx+o.sw&&startY>=o.sy&&startY<=o.sy+o.sh){hit=i;break}}
                            if(hit>=0){panel.selectedShape=hit;panel.selection=[hit];panel.selectedNodes=[]}
                            return
                        }
                        if(["Pen","Zoom"].includes(tool))return
                        const previous=panel.selectedShape
                        if(tool==="Shape"){startShape(mouse);return}
                        if (["Select","Eraser"].includes(tool)) {
                            const hits=design.pickHits(mouse.x,mouse.y,tool==="Select"&&!(mouse.modifiers&Qt.ControlModifier))
                            const idx=hits.length?hits[(mouse.modifiers&Qt.AltModifier)?(hits.indexOf(previous)+1)%hits.length:0]:-1
                            if(tool==="Eraser"){panel.selection=[];panel.selectedShape=idx;eraserArmed=idx;eraserCanceled=false;return}
                            if(idx<0){marqueeStart=true;if(!(mouse.modifiers&Qt.ShiftModifier)){panel.selection=[];panel.selectedShape=-1}return}
                            wasSelected=idx===previous; panel.selectedShape=idx
                            if(idx!==previous)transformMode=false
                            let list=panel.selection.slice(),at=list.indexOf(idx)
                            if(mouse.modifiers&Qt.ShiftModifier){if(at>=0)list.splice(at,1);else list.push(idx)}
                            else if(at<0)list=[idx]
                            panel.selection=list; if(!list.includes(idx)){panel.selectedShape=list.length?list[list.length-1]:-1;return}
                            const members=panel.selectedIndices()
                            if(!members.length)return
                            const o=shapes.get(members.includes(idx)?idx:members[0]);originX=o.sx;originY=o.sy;originalW=o.sw;originalH=o.sh;originalAngle=o.angle
                            moving=members.map(function(i){const n=shapes.get(i);return [i,n.sx,n.sy]})
                        } else {
                            // R6: no press-create — arm the spawn; the move handler
                            // creates once the shared drag threshold is crossed, so a
                            // pure click leaves no node and no undo entry.
                            panel.selection=[]
                            panel.selectedShape=-1
                            pendingCreate=true
                        }
                    }
                    onPositionChanged: function(mouse) {
                        if(panel.tool==="Pen"){panel.penHover=[mouse.x/width,mouse.y/height,!!(mouse.modifiers&Qt.ShiftModifier)];return}
                        if(isRectangle() && panel.rectangleStage && (pressed||panel.rectangleStage===2)) {
                            const pt=rectanglePoint(mouse);panel.rectangleDraft=JSON.parse(rectangleController.preview(pt[0],pt[1],pt[2],pt[3]));return
                        }
                        if(!pressed)return
                        const x=mouse.x/width,y=mouse.y/height,dx=x-startX,dy=y-startY,tool=panel.tool
                        if(Math.hypot(dx*width,dy*height)*panel.zoom>=3){moved=true;if(tool==="Select")textPickDelay.stop()}
                        if(moved&&pendingCreate){
                            // R6: threshold crossed → spawn the generic node here.
                            // The moved-predicate above is the single drag-threshold
                            // source (no second constant); the box is set below.
                            pendingCreate=false
                            const gx=panel.gridSpec.x,gy=panel.gridSpec.y
                            const xx=panel.snapEnabled?Drawing.span(startX,startX+.001,gx):[startX,.001]
                            const yy=panel.snapEnabled?Drawing.span(startY,startY+.001,gy):[startY,.001]
                            shapes.append(Tools.copy({uid:"node-"+(++panel.serial),label:tool,sx:xx[0],sy:yy[0],sw:xx[1],sh:yy[1],kind:tool,tint:panel.ink.toString(),caption:"",padding:0}))
                            panel.selectedShape=shapes.count-1
                        }
                        const i=panel.selectedShape
                        if(tool==="Shape") {
                            if(!shapeBox||shapeIndex<0||!moved)return
                            if(shapeMode==="text-curve"){
                                const item=renderedObjects.itemAt(shapeIndex), p=item.mapFromItem(design,mouse.x,mouse.y)
                                panel.adjustTextCurve(shapeIndex,shapeBox.textCurve+(p.y-shapeTextStart.y)/item.unit,
                                    shapeTextTracking?shapeBox.textTracking+(p.x-shapeTextStart.x)/(12*item.unit):undefined);return
                            }
                            if(shapeMode==="round-corner") {
                                // B3 (Step 26): the radius drag delta lives in the
                                // unflipped local space — mirror it per axis.
                                const fdx=(shapeBox.flipX?-dx:dx)*panel.gridSpec.w
                                const fdy=(shapeBox.flipY?-dy:dy)*panel.gridSpec.h
                                const r=Vector.dragRectangleCorner(radiusAnchor,shapeBox.corner,shapeBox.sw*panel.gridSpec.w,shapeBox.sh*panel.gridSpec.h,fdx,fdy)
                                if(shapeBox.kind==="Path") {
                                    const rounded=Vector.convert({kind:"Rectangle",corner:r},shapeBox.sw*panel.gridSpec.w,shapeBox.sh*panel.gridSpec.h)
                                    shapes.set(shapeIndex,{corner:r,vector:JSON.stringify(rounded)})
                                } else shapes.setProperty(shapeIndex,"corner",r)
                                return
                            }
                            if(shapeMode==="marquee"){activeBox=Gesture.box(startX,startY,x,y,width,height,false,false);return}
                            const pt=localShape(x,y), data=shapeController.move(pt[0],pt[1],!!(mouse.modifiers&Qt.AltModifier))
                            const next=JSON.parse(data);shapes.set(shapeIndex,{kind:"Path",vector:data,closed:next.closed})
                            return
                        }
                        if(tool==="Text"){if(moved&&textTarget<0)activeBox=Gesture.box(startX,startY,x,y,width,height,false,false);return}
                        if(tool==="Select"&&marqueeStart&&panel.freehandPick){if(samples.length<1200&&moved)samples=samples.concat([[x,y]]);return}
                        if(["Crop","Zoom"].includes(tool)||(tool==="Select"&&marqueeStart)||(tool==="Eraser"&&!eraserCanceled)){if(moved)activeBox=Gesture.box(startX,startY,x,y,width,height,false,false);return}
                        if(i<0||["Pen","Eraser","Text"].includes(tool))return
                        if(tool==="Select") {
                            if(!moving.length)return
                            const primary={sw:originalW,sh:originalH},gx=panel.gridSpec.x,gy=panel.gridSpec.y
                            // R5: clamp against the true rotated footprint — place()
                            // is fed the VISUAL box (value shifted by the origin
                            // offset); at θ=0 dx=dy=0, vw=w, vh=h so the expression
                            // reduces byte-identically to the old one.
                            const fp=Footprint.visualBox(primary.sw,primary.sh,originalAngle)
                            let nx=panel.snapEnabled&&fp.vw<=gx[gx.length-1]-gx[0]?Drawing.place(originX+dx+fp.dx,fp.vw,gx)-fp.dx-originX:dx
                            let ny=panel.snapEnabled&&fp.vh<=gy[gy.length-1]-gy[0]?Drawing.place(originY+dy+fp.dy,fp.vh,gy)-fp.dy-originY:dy
                            if(panel.snapEnabled && panel.objectGuides && !(mouse.modifiers & Qt.AltModifier)) {
                                const targets=panel.alignmentTargets(moving.map(function(m){return m[0]}))
                                const ax=Drawing.smartSnap(originX+dx,primary.sw,targets.x,6/(width*panel.zoom))
                                const ay=Drawing.smartSnap(originY+dy,primary.sh,targets.y,6/(height*panel.zoom))
                                panel.guideX=ax.guide;panel.guideY=ay.guide
                                if(ax.guide>=0)nx=dx+ax.delta
                                if(ay.guide>=0)ny=dy+ay.delta
                            } else if(mouse.modifiers & Qt.AltModifier){nx=dx;ny=dy;panel.guideX=-1;panel.guideY=-1}
                            for(const m of moving)shapes.set(m[0],{sx:m[1]+nx,sy:m[2]+ny})
                            panel.pickPivot=null;panel.pickRevision++
                        } else {
                            const radial=tool==="Polygon",center=radial||!!(mouse.modifiers&Qt.ShiftModifier),square=radial||!!(mouse.modifiers&Qt.ControlModifier)
                            const b=Gesture.box(startX,startY,x,y,width,height,center,square)
                            if(panel.snapEnabled&&!center&&!square){const xx=Drawing.span(startX,x,panel.gridSpec.x),yy=Drawing.span(startY,y,panel.gridSpec.y);b.sx=xx[0];b.sw=xx[1];b.sy=yy[0];b.sh=yy[1]}
                            if(radial)b.angle=Math.atan2(dy*height,dx*width)*180/Math.PI+90
                            shapes.set(i,b)
                        }
                    }
                }
                Rectangle {
                    readonly property var draft: panel.rectangleDraft
                    visible: !!draft && !draft.line && draft.w>0 && draft.h>0
                    x:visible?draft.x:0; y:visible?draft.y:0
                    width:visible?draft.w:0; height:visible?draft.h:0
                    rotation:visible?draft.angle:0
                    radius:Math.min(width/2,height/2,panel.rectangleRadius*design.width/panel.gridSpec.w)
                    color:Qt.rgba(panel.ink.r,panel.ink.g,panel.ink.b,.28)
                    border.color:"#168aff"; border.width:1/panel.zoom
                }
                Rectangle {
                    readonly property var line:panel.rectangleDraft ? panel.rectangleDraft.line : null
                    visible:!!line
                    x:visible?line[0]:0; y:visible?line[1]:0
                    width:visible?Math.hypot(line[2]-line[0],line[3]-line[1]):0; height:1/panel.zoom
                    rotation:visible?Math.atan2(line[3]-line[1],line[2]-line[0])*180/Math.PI:0
                    transformOrigin:Item.Left; color:"#168aff"
                }
                Rectangle {visible:panel.guideX>=0;x:panel.guideX*design.width;width:1/panel.zoom;height:design.height;color:"#ec5689"}
                Rectangle {visible:panel.guideY>=0;y:panel.guideY*design.height;height:1/panel.zoom;width:design.width;color:"#ec5689"}
                Item {
                    id: handleDrag
                    anchors.fill: parent
                    visible: !panel.editingTextUid && panel.selectedShape>=0 && !!box && (panel.tool==="Select" || panel.tool==="Text" && shapes.get(panel.selectedShape).kind==="Text")
                    property bool active: false
                    property string before
                    property var priorPivot
                    readonly property var textItem: {
                        const revision=panel.pickRevision, chosen=panel.selectedIndices()
                        if(chosen.length!==1)return null
                        const o=shapes.get(chosen[0]);if(o.kind!=="Text"||o.skew||o.skewY||o.flipX||o.flipY)return null
                        return renderedObjects.itemAt(chosen[0])
                    }
                    readonly property var box: {
                        const revision=panel.pickRevision
                        const chosen=panel.selectedIndices()
                        if(!chosen.length)return null
                        let l=Infinity,t=Infinity,r=-Infinity,b=-Infinity
                        for(const i of chosen){
                            const o=shapes.get(i),item=renderedObjects.itemAt(i)
                            if(item){
                                const geometry=[item.x,item.y,item.rotation,o.skew,o.skewY,o.flipX,o.flipY]
                                const ink=item.selectionBox,x0=ink.l,y0=ink.t,x1=ink.r,y1=ink.b
                                for(const xy of [[x0,y0],[x1,y0],[x1,y1],[x0,y1]]){
                                    const p=item.mapToItem(design,xy[0],xy[1]);l=Math.min(l,p.x);t=Math.min(t,p.y);r=Math.max(r,p.x);b=Math.max(b,p.y)
                                }
                            } else {
                                l=Math.min(l,o.sx*width);t=Math.min(t,o.sy*height);r=Math.max(r,(o.sx+o.sw)*width);b=Math.max(b,(o.sy+o.sh)*height)
                            }
                        }
                        return {l:l,t:t,r:r,b:b}
                    }
                    VectorGlyph {
                        visible: !!handleDrag.box && !pointer.transformMode
                        x:handleDrag.box?(handleDrag.box.l+handleDrag.box.r-width)/2:0
                        y:handleDrag.box?(handleDrag.box.t+handleDrag.box.b-height)/2:0
                        width:12/panel.zoom;height:12/panel.zoom;pathData:Glyphs.symbols.close
                        ink:panel.showPaper?"#252525":"#e6e6e6";weight:2
                    }
                    Repeater {
                        model:[ ["tl",0,0,0],["t",.5,0,0],["tr",1,0,90],["r",1,.5,90],["br",1,1,180],["b",.5,1,0],["bl",0,1,270],["l",0,.5,90],["pivot",.5,.5,0] ]
                        delegate: Item {
                            id: grip
                            objectName:"pick-grip-"+modelData[0]
                            required property var modelData
                            readonly property bool pivot: modelData[0]==="pivot"
                            readonly property bool corner:modelData[1]!==.5 && modelData[2]!==.5
                            readonly property bool rotating:pointer.transformMode
                            readonly property var b:handleDrag.box
                            readonly property real offset:rotating&&!pivot?10/panel.zoom:0
                            readonly property real dx:(modelData[1]*2-1)*offset
                            readonly property real dy:(modelData[2]*2-1)*offset
                            readonly property var point: {
                                if(pivot&&panel.pickPivot)return Qt.point(panel.pickPivot[0],panel.pickPivot[1])
                                const item=handleDrag.textItem
                                if(item){
                                    const geometry=[item.x,item.y,item.width,item.height,item.rotation,panel.pickRevision]
                                    const rect=item.textInkBounds
                                    return item.mapToItem(design,rect.x+rect.width*modelData[1]+dx,rect.y+rect.height*modelData[2]+dy)
                                }
                                return Qt.point(b?b.l+(b.r-b.l)*modelData[1]+dx:0,b?b.t+(b.b-b.t)*modelData[2]+dy:0)
                            }
                            visible: !!b && (!pivot || rotating)
                            width:(rotating?17:8)/panel.zoom; height:width
                            x:point.x-width/2;y:point.y-height/2
                            Rectangle {anchors.fill:parent;visible:!grip.rotating;color:"#0c0c0c";border.color:panel.showPaper?"#0c0c0c":"#dddddd";border.width:1/panel.zoom}
                            VectorGlyph {
                                anchors.fill:parent;visible:grip.rotating
                                pathData:Glyphs.symbols[grip.pivot?"rotate-pivot":grip.corner?"rotate-corner":"skew-handle"]
                                rotation:grip.modelData[3];halo:true;ink:"#161616"
                            }
                            MouseArea {
                                anchors.fill:parent; anchors.margins:-4/panel.zoom
                                cursorShape:grip.pivot?Qt.SizeAllCursor:grip.rotating&&!grip.corner?(grip.modelData[1]===.5?Qt.SizeHorCursor:Qt.SizeVerCursor):Qt.CrossCursor
                                onPressed:function(m){
                                    const p=mapToItem(design,m.x,m.y),data=panel.selectionData()
                                    data.mode=pointer.transformMode?"rotate":"resize";data.width=design.width;data.height=design.height;data.pivot=panel.pickPivot
                                    data.snapRotation=panel.snapRotation;data.primary=panel.selectedShape>=0?shapes.get(panel.selectedShape).uid:""
                                    if(grip.b)data.bounds=[grip.b.l,grip.b.t,grip.b.r,grip.b.b]
                                    if(data.mode==="resize"&&handleDrag.textItem){const r=handleDrag.textItem.textInkBounds;data.localBounds=[r.x,r.y,r.x+r.width,r.y+r.height]}
                                    handleDrag.before=panel.snapshot();handleDrag.priorPivot=panel.pickPivot
                                    handleDrag.active=pickController.begin(JSON.stringify(data),grip.modelData[0],p.x,p.y)
                                }
                                onPositionChanged:function(m){if(pressed&&handleDrag.active){const p=mapToItem(design,m.x,m.y);pickController.move(p.x,p.y,!!(m.modifiers&Qt.ShiftModifier),!!(m.modifiers&Qt.AltModifier),!!(m.modifiers&Qt.ControlModifier))}}
                                onDoubleClicked:if(grip.pivot)panel.pickPivot=null
                                onReleased:{pickController.end();handleDrag.active=false;panel.rotationSnapAngle=-1;panel.record(handleDrag.before)}
                                onCanceled:{pickController.end();handleDrag.active=false;panel.rotationSnapAngle=-1;panel.restore(JSON.parse(handleDrag.before),false);panel.pickPivot=handleDrag.priorPivot}
                            }
                        }
                    }
                }
                Repeater {
                    model: {
                        const revision=panel.pickRevision
                        // B4 (Step 25): notch grips are Shape-tool-exclusive —
                        // under Select/Pick they never render (rotation and
                        // snapping keep their own grips inside handleDrag).
                        if(panel.tool!=="Shape")return []
                        const chosen=panel.selectedIndices()
                        if(chosen.length!==1)return []
                        const o=shapes.get(chosen[0])
                        if(o.kind!=="Polygon")return []
                        const item=renderedObjects.itemAt(chosen[0])
                        if(!item)return []
                        const mid=Vector.polygonMidpoints(o),out=[]
                        for(let e=0;e<mid.length;e++){
                            const p=item.mapToItem(design,mid[e][0]*item.width,mid[e][1]*item.height)
                            out.push({x:p.x,y:p.y,edge:e})
                        }
                        return out
                    }
                    delegate: Item {
                        id: notchGrip
                        objectName:"notch-grip"
                        required property var modelData
                        readonly property var gripItem: panel.selectedShape>=0?renderedObjects.itemAt(panel.selectedShape):null
                        readonly property var gripCenter: gripItem?gripItem.mapToItem(design,gripItem.width/2,gripItem.height/2):null
                        readonly property real notchT: {
                            // B4: grips read the MAX entry — the uniform depth.
                            const o=panel.selectedShape>=0?shapes.get(panel.selectedShape):null
                            if(!o||!o.notches)return 0
                            let arr=[]
                            try{arr=JSON.parse(o.notches)}catch(e){arr=[]}
                            if(!(arr instanceof Array))arr=[]
                            let m=0
                            for(let i=0;i<arr.length;i++){const v=Number(arr[i]);if(isFinite(v)&&v>m)m=v}
                            return Math.min(0.99,Math.max(0,m))
                        }
                        visible: panel.tool==="Shape"
                        width: 8/panel.zoom; height: width
                        x: gripCenter?modelData.x+(gripCenter.x-modelData.x)*notchT-width/2:0
                        y: gripCenter?modelData.y+(gripCenter.y-modelData.y)*notchT-height/2:0
                        Rectangle {
                            anchors.fill:parent; color:"#168aff"
                            border.color:panel.showPaper?"#0c0c0c":"#ffffff"; border.width:1/panel.zoom
                            radius:width/2
                        }
                        MouseArea {
                            anchors.fill:parent; anchors.margins:-4/panel.zoom
                            preventStealing:true; cursorShape:Qt.SizeAllCursor
                            property string before:""
                            property real midX:0
                            property real midY:0
                            property real ctrX:0
                            property real ctrY:0
                            onPressed:function(m){
                                const idx=panel.selectedShape
                                const o=idx>=0?shapes.get(idx):null
                                const item=idx>=0?renderedObjects.itemAt(idx):null
                                if(!o||o.kind!=="Polygon"||o.locked||o.hidden||!item){m.accepted=false;return}
                                before=panel.snapshot()
                                midX=notchGrip.modelData.x;midY=notchGrip.modelData.y
                                const c=item.mapToItem(design,item.width/2,item.height/2)
                                ctrX=c.x;ctrY=c.y
                            }
                            onPositionChanged:function(m){
                                if(!pressed)return
                                const p=mapToItem(design,m.x,m.y)
                                const vx=ctrX-midX,vy=ctrY-midY,den=vx*vx+vy*vy
                                if(den<=0)return
                                    // B4: raw projection → soft limit (1:1 to
                                    // 0.95, then 0.1× rate to the 0.99 max).
                                    const raw=((p.x-midX)*vx+(p.y-midY)*vy)/den
                                    const t=Vector.notchDragT(raw)
                                const idx=panel.selectedShape,o=shapes.get(idx)
                                let arr=[]
                                if(o.notches){try{arr=JSON.parse(o.notches)}catch(e){arr=[]}}
                                if(!(arr instanceof Array))arr=[]
                                const count=Math.max(3,Math.min(24,Number(o.sides)||5))
                                while(arr.length<count)arr.push(0)
                                    // Uniform: all midpoints move together.
                                    for(let e=0;e<arr.length;e++)arr[e]=t
                                shapes.setProperty(idx,"notches",JSON.stringify(arr))
                            }
                            onReleased:{panel.record(before)}
                            onCanceled:{panel.restore(JSON.parse(before),false)}
                        }
                    }
                }
                MouseArea {
                    anchors.fill:parent
                    enabled: navigation.visible && (panel.tool==="Select"||panel.tool==="Shape") && !panel.responsivePreview
                    acceptedButtons:Qt.RightButton
                    onClicked:function(mouse) {
                        // Step 40 (T2): Shape-tool right-click resolves a
                        // segment on the selected object and opens the modal
                        // at the cursor; every other tool keeps the Select
                        // path below byte-identical.
                        if(panel.tool==="Shape"){
                            panel.shapeSegmentPopup(mouse.x/design.width,mouse.y/design.height,mapToItem(panel.contentItem,mouse.x,mouse.y))
                            return
                        }
                        const hits=design.pickHits(mouse.x,mouse.y,true)
                        const b=handleDrag.box,selected=panel.selectionRoots()
                        const within=selected.length>1&&b&&mouse.x>=b.l&&mouse.x<=b.r&&mouse.y>=b.t&&mouse.y<=b.b
                        if(!hits.length&&!within&&(!objectClipboard||!objectClipboard.hasLayers))return
                        const target=hits.length?hits[0]:-1
                        if(target>=0&&!within&&!selected.includes(target)) {
                            panel.selection=[target];panel.selectedShape=target
                            panel.selectedNodes=[];pointer.transformMode=false
                        }
                        const p=mapToItem(panel.contentItem,mouse.x,mouse.y)
                        pickOrderMenu.onObject=target>=0||within
                        pickOrderMenu.popup(panel.contentItem,p)
                    }
                }
                MouseArea {
                    anchors.fill:parent; acceptedButtons:Qt.RightButton
                    enabled:navigation.visible&&panel.tool==="Zoom"&&!panel.responsivePreview
                    onClicked:function(m){const p=mapToItem(viewport,m.x,m.y);panel.zoomAt(panel.zoomModeIn?0.8:1.25,p.x,p.y)}
                }
                Rectangle {
                    objectName:"crop-frame"
                    readonly property var box:pointer.activeBox||(panel.tool==="Crop"?(panel.pendingCrop||panel.selectionCropBox()):null)
                    visible: !!box
                    x: visible ? box.sx*design.width : 0; y: visible ? box.sy*design.height : 0
                    width: visible ? box.sw*design.width : 0; height: visible ? box.sh*design.height : 0
                    color: "#182289ee"; border.color: "#2289ee"
                }
                // T8 floating action bar: visible only while a crop target is
                // pending (AC1 amended — bound to pendingCrop, which the release
                // gate already requires; a targetless marquee stays a no-op).
                // Anchored to the live box, clamped inside the viewport.
                Rectangle {
                    id: cropActionBar
                    objectName: "cropActionBar"
                    visible: !!panel.pendingCrop
                    z: 1100
                    radius: 8
                    color: panelTheme.panel
                    border.color: panelTheme.button
                    width: barRow.implicitWidth + 16
                    height: barRow.implicitHeight + 10
                    // Swallow presses on the padding so they never fall through
                    // to the canvas marquee underneath.
                    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
                    Row {
                        id: barRow
                        anchors.centerIn: parent
                        spacing: 4
                        // Step 38c (T8): In/Out selector — segmented StudioButtons with
                        // active styling, ships working (no dead placeholder), default In.
                        Row { spacing: 2
                            StudioButton { objectName: "cropModeIn"; text: "In"; hint: "Keep inside the crop box"
                                active: !!panel.pendingCrop && panel.pendingCrop.mode!=="Out"
                                onClicked: panel.setCropMode("In") }
                            StudioButton { objectName: "cropModeOut"; text: "Out"; hint: "Keep outside the crop box"
                                active: !!panel.pendingCrop && panel.pendingCrop.mode==="Out"
                                onClicked: panel.setCropMode("Out") }
                        }
                        StudioButton { objectName: "cropBarApply"; text: "Apply Crop"; iconName: "crop"
                            enabled: panel.cropComposable()
                            hint: "Apply the crop box (Return)"; onClicked: panel.applyCrop() }
                        StudioButton { objectName: "cropBarCancel"; text: "Cancel"; iconName: "close"
                            hint: "Dismiss the crop box (Esc)"; onClicked: panel.pendingCrop=null }
                    }
                    // Preferred above the box; below when the top would clip the
                    // viewport; otherwise beside (right), clamped — never off-screen.
                    function anchorBar() {
                        const box = panel.pendingCrop
                        if (!box) return [0, 0]
                        // mapToItem results are not notifiable: touch the view
                        // transform so x/y re-evaluate on pan/zoom/layout changes.
                        const view = panel.zoom + panel.panX + panel.panY + (panel.layoutMode ? 1 : 0)
                        const gap = 8, bw = width, bh = height
                        const px = box.sx * design.width, py = box.sy * design.height
                        const pw = box.sw * design.width, ph = box.sh * design.height
                        const v0 = viewport.mapToItem(parent, 0, 0)
                        const v1 = viewport.mapToItem(parent, viewport.width, viewport.height)
                        const minX = Math.max(0, Math.min(v0.x, v1.x)), maxX = Math.min(design.width, Math.max(v0.x, v1.x))
                        const minY = Math.max(0, Math.min(v0.y, v1.y)), maxY = Math.min(design.height, Math.max(v0.y, v1.y))
                        let x, y
                        if (py - bh - gap >= minY) { y = py - bh - gap; x = px + (pw - bw) / 2 }
                        else if (py + ph + gap + bh <= maxY) { y = py + ph + gap; x = px + (pw - bw) / 2 }
                        else { x = px + pw + gap; y = py }
                        x = Math.min(Math.max(x, minX), Math.max(minX, maxX - bw))
                        y = Math.min(Math.max(y, minY), Math.max(minY, maxY - bh))
                        return [x, y]
                    }
                    x: { const p = anchorBar(); return p[0] }
                    y: { const p = anchorBar(); return p[1] }
                }
                VS.Shape {
                    visible:pointer.pressed&&pointer.marqueeStart&&panel.freehandPick&&pointer.samples.length>1
                    VS.ShapePath {
                        strokeColor:"#2289ee";strokeWidth:1/panel.zoom;fillColor:"#182289ee";strokeStyle:VS.ShapePath.DashLine
                        PathSvg {path:pointer.pressed&&pointer.marqueeStart&&panel.freehandPick&&pointer.samples.length>1?pointer.samples.map(function(p,i){return (i?" L ":"M ")+(p[0]*design.width)+" "+(p[1]*design.height)}).join("")+" Z":""}
                    }
                }
                MouseArea {
                    id:joinPointer;anchors.fill:parent;z:15
                    enabled:panel.manualMerging&&!panel.responsivePreview;hoverEnabled:enabled;preventStealing:true
                    property var source:null
                    property var target:null
                    property bool moved:false
                    property point current:Qt.point(0,0)
                    readonly property var endpoints: {
                        if(!panel.manualMerging)return []
                        const revision=panel.pickRevision, result=[]
                        for(const uid of panel.manualMergeIds){
                            const i=panel.layerIndex(uid),item=i>=0?renderedObjects.itemAt(i):null
                            if(!item)continue
                            const o=Tools.copy(shapes.get(i)),v=Vector.convert(o,o.sw*panel.gridSpec.w,o.sh*panel.contentHeightPx)
                            if(o.locked||o.hidden||v.closed||v.nodes.length<2)continue
                            for(const end of [0,1]){
                                const n=v.nodes[end?v.nodes.length-1:0],p=item.mapToItem(design,n.x*item.width,n.y*item.height)
                                result.push({uid:uid,end:end,x:p.x,y:p.y})
                            }
                        }
                        return result
                    }
                    function nearest(x,y,skip){
                        let closest=null,d=12/panel.zoom
                        for(const p of endpoints){
                            if(skip&&p.uid===skip.uid&&p.end===skip.end)continue
                            const distance=Math.hypot(x-p.x,y-p.y)
                            if(distance<d){d=distance;closest=p}
                        }
                        return closest
                    }
                    cursorShape:source?Qt.ClosedHandCursor:target?Qt.OpenHandCursor:Qt.ArrowCursor
                    onPressed:function(m){
                        source=nearest(m.x,m.y,null);target=null;moved=false
                        current=Qt.point(m.x,m.y)
                        if(!source)m.accepted=false
                    }
                    onPositionChanged:function(m){
                        current=Qt.point(m.x,m.y);target=nearest(m.x,m.y,source)
                        if(source&&Math.hypot(m.x-source.x,m.y-source.y)*panel.zoom>3)moved=true
                    }
                    onReleased:function(m){
                        const from=source,to=nearest(m.x,m.y,source)
                        source=null;target=null
                        if(panel.manualMerging&&from&&to&&(moved||Math.hypot(m.x-from.x,m.y-from.y)*panel.zoom>3))
                            panel.joinManualEndpoints(from,to)
                    }
                    onCanceled:{source=null;target=null}
                    onExited:if(!pressed)target=null
                    VS.Shape {
                        visible:!!joinPointer.source
                        VS.ShapePath {
                            fillColor:"transparent";strokeColor:"#ff9933";strokeWidth:2/panel.zoom;strokeStyle:VS.ShapePath.DashLine
                            PathSvg {path:{const a=joinPointer.source,b=joinPointer.target||joinPointer.current;return a?"M"+a.x+" "+a.y+" L"+b.x+" "+b.y:""}}
                        }
                    }
                    Repeater {
                        model:joinPointer.endpoints
                        delegate:Rectangle {
                            required property var modelData
                            readonly property bool chosen:!!joinPointer.target&&joinPointer.target.uid===modelData.uid&&joinPointer.target.end===modelData.end
                            width:(chosen?15:10)/panel.zoom;height:width;radius:width/2
                            x:modelData.x-width/2;y:modelData.y-height/2
                            color:chosen?"#5bd397":"#ff9933";border.color:"#252525";border.width:1/panel.zoom
                        }
                    }
                }
                MouseArea {
                    id:segmentPointer
                    objectName:"segment-delete-input"
                    anchors.fill:parent
                    z:12
                    enabled:navigation.visible&&!panel.responsivePreview&&panel.tool==="Virtual Segment Delete"
                    hoverEnabled:enabled;acceptedButtons:Qt.LeftButton;preventStealing:true
                    cursorShape:panel.segmentPreview.length?Qt.PointingHandCursor:Qt.CrossCursor
                    property real startX:0
                    property real startY:0
                    property bool dragged:false
                    property bool freehand:false
                    property bool canceled:false
                    property var samples:[]
                    property string beforeEdit:""
                    function movement(x,y){return Math.hypot((x-startX)*width,(y-startY)*height)*panel.zoom>3}
                    onPressed:function(event){
                        startX=event.x/width;startY=event.y/height
                        beforeEdit=panel.snapshot()
                        dragged=false;canceled=false;freehand=!!(event.modifiers&Qt.AltModifier)
                        samples=[[startX,startY]]
                        panel.clearSegmentPreview();panel.segmentStatus=""
                        panel.segmentGesture={scene:design.segmentSceneCached(),targets:null,x:startX,y:startY}
                    }
                    // Qt normally swallows a second press/release when a
                    // double-click is accepted. Segment Delete has no double-click action.
                    onDoubleClicked:function(event){event.accepted=false}
                    onPositionChanged:function(event){
                        if(pressed&&canceled)return
                        const x=event.x/width,y=event.y/height
                        if(pressed&&movement(x,y))dragged=true
                        if(pressed&&dragged){
                            if(freehand){
                                if(samples.length<2000)samples=samples.concat([[x,y]])
                                panel.segmentTrace=samples
                            } else panel.segmentArea=Gesture.box(startX,startY,x,y,width,height,false,false)
                        }
                        design.segmentQuery(x,y,pressed&&dragged,freehand,false)
                    }
                    onReleased:function(event){
                        const x=event.x/width,y=event.y/height
                        if(!canceled&&panel.segmentGesture){
                            design.segmentQuery(x,y,dragged||movement(x,y),freehand,true)
                            panel.record(beforeEdit)
                        }
                        panel.clearSegmentPreview()
                    }
                    onCanceled:{canceled=true;panel.clearSegmentPreview()}
                    onExited:if(!pressed)panel.clearSegmentPreview()
                }
                Rectangle {
                    readonly property var area:panel.segmentArea
                    z:13;visible:!!area
                    x:area?area.sx*design.width:0;y:area?area.sy*design.height:0
                    width:area?area.sw*design.width:0;height:area?area.sh*design.height:0
                    color:"#102289ee"
                }
                VS.Shape {
                    z:14;visible:panel.tool==="Virtual Segment Delete"
                    VS.ShapePath {
                        strokeColor:"#2289ee";strokeWidth:1/panel.zoom;fillColor:"transparent";strokeStyle:VS.ShapePath.DashLine
                        PathSvg {path:{
                            const a=panel.segmentArea;if(!a)return ""
                            const x=a.sx*design.width,y=a.sy*design.height,w=a.sw*design.width,h=a.sh*design.height
                            return "M"+x+" "+y+" h"+w+" v"+h+" h"+(-w)+" Z"
                        }}
                    }
                    VS.ShapePath {
                        strokeColor:"#2289ee";strokeWidth:1/panel.zoom;fillColor:"transparent";strokeStyle:VS.ShapePath.DashLine
                        PathSvg {path:panel.segmentTrace.map((p,i)=>(i?" L ":"M ")+p[0]*design.width+" "+p[1]*design.height).join("")}
                    }
                    VS.ShapePath {
                        strokeColor:"#f05240";strokeWidth:3.5/panel.zoom;fillColor:"transparent"
                        PathSvg {path:panel.segmentPreview.map(line=>line.map((p,i)=>(i?" L ":"M ")+p[0]*design.width+" "+p[1]*design.height).join("")).join(" ")}
                    }
                }
                Repeater {
                    model: panel.penPoints
                    delegate: Rectangle {
                        required property var modelData
                        width: 7; height: 7; radius: 4; color: "#168aff"
                        x: modelData[0]*design.width-width/2; y: modelData[1]*design.height-height/2
                    }
                }
                VS.Shape {
                    visible: panel.tool==="Pen" && panel.penPoints.length>0 && !!panel.penHover
                    VS.ShapePath {
                        strokeColor:"#168aff";strokeWidth:1/panel.zoom;fillColor:"transparent"
                        PathSvg {path:{
                            if(!(panel.penPoints.length>0&&panel.penHover))return ""
                            const base=panel.penPoints[panel.penPoints.length-1],h=panel.penHover
                            const s=AngleSnap.angleSnap(h[0],h[1],base[0],base[1],design.width,design.height,Math.PI/4,h[2])
                            return "M"+(base[0]*design.width)+" "+(base[1]*design.height)+" L"+(s[0]*design.width)+" "+(s[1]*design.height)
                        }}
                    }
                }
            }

            Item {
                id: pageGrip
                objectName:"page-height-grip"
                visible:navigation.visible&&!panel.responsivePreview&&design.width>0
                x:design.x;y:design.y+design.height
                width:design.width;height:28/panel.zoom
                z:20
                Rectangle {
                    width:parent.width;height:1.5/panel.zoom
                    color:heightDrag.containsMouse||heightDrag.pressed?"#70aaff":"#75757e"
                }
                Rectangle {
                    anchors.horizontalCenter:parent.horizontalCenter
                    width:Math.min(parent.width,222/panel.zoom);height:25/panel.zoom
                    radius:5/panel.zoom;color:heightDrag.pressed?"#164979":heightDrag.containsMouse?"#333f51":"#252830"
                    border.color:pageGrip.activeFocus||heightDrag.containsMouse||heightDrag.pressed?"#70aaff":"#606673"
                    Row {
                        anchors.centerIn:parent;spacing:4/panel.zoom
                        VectorGlyph {width:14/panel.zoom;height:14/panel.zoom;pathData:Glyphs.symbols["page-height"];ink:"#f2f4fa";weight:1.9}
                        Label {color:"#f2f4fa";font.pixelSize:12/panel.zoom;text:"Page height · "+panel.contentHeightPx+" px"}
                    }
                }
                activeFocusOnTab:visible
                Accessible.role:Accessible.Button
                Accessible.name:"Page height, "+panel.contentHeightPx+" pixels"
                Accessible.description:"Drag the bottom edge to resize the page, or activate to enter a height."
                Accessible.onPressAction: heightDialog.open()
                Keys.onReturnPressed:heightDialog.open()
                Keys.onSpacePressed:heightDialog.open()
                MouseArea {
                    id:heightDrag
                    anchors.fill:parent;hoverEnabled:true;preventStealing:true
                    cursorShape:Qt.SizeVerCursor
                    property real originY:0
                    property real pointerY:0
                    property real startPan:0
                    property real extra:0
                    property real pxPerUnit:1
                    property int startHeight:0
                    property int minimum:0
                    property bool moved:false
                    property string before:""
                    function updateHeight(){
                        const next=startHeight+(pointerY-originY+extra)/pxPerUnit
                        panel.setContentHeight(Math.max(minimum,Math.round(next/4)*4),true)
                    }
                    onPressed:function(e){
                        if(panel.editingTextUid)panel.finishTextEdit(false)
                        pageGrip.forceActiveFocus(); before=panel.snapshot();startHeight=panel.contentHeightPx
                        startPan=panel.panY;extra=0;moved=false;pxPerUnit=design.height/startHeight*panel.zoom
                        originY=mapToItem(viewport,e.x,e.y).y;pointerY=originY
                        minimum=panel.deviceHeight
                        // Do not shrink the manual page edge past existing layers.
                        for(let i=0;i<shapes.count;i++) {
                            for(const pt of design.objectPolygon(i))minimum=Math.max(minimum,Math.ceil(pt[1]*startHeight-1e-6))
                        }
                        minimum=Math.min(startHeight,minimum)
                    }
                    onPositionChanged:function(e){
                        if(!pressed)return
                        pointerY=mapToItem(viewport,e.x,e.y).y
                        if(Math.abs(pointerY-originY)>3)moved=true
                        if(moved)updateHeight()
                    }
                    onReleased:{if(moved)panel.record(before);else heightDialog.open()}
                    onCanceled:{panel.setContentHeight(startHeight,true);panel.panY=startPan}
                    Timer {
                        interval:35;repeat:true
                        running:heightDrag.pressed&&heightDrag.moved&&heightDrag.pointerY>=viewport.height-24&&panel.contentHeightPx<4000
                        onTriggered:{
                            const previous=panel.contentHeightPx
                            heightDrag.extra+=12
                            heightDrag.updateHeight()
                            const increase=(panel.contentHeightPx-previous)*heightDrag.pxPerUnit
                            if(increase>0)panel.panY-=increase
                        }
                    }
                    ToolTip.visible:containsMouse&&!pressed
                    ToolTip.delay:650
                    ToolTip.text:"Drag down to extend the page. Click to set an exact height."
                }
            }

            Flickable {
                id: flowPreview
                x: surface.bounds.x; y: surface.bounds.y
                width: surface.bounds.w; height: surface.bounds.h
                visible: panel.responsivePreview
                clip: true
                contentHeight: flow.height + 2 * inset
                readonly property real ratio: width / panel.previewWidth
                readonly property real inset: Drawing.grid(panel.previewWidth<600,panel.foldHeight(panel.previewWidth),panel.previewWidth).gutter * ratio
                Column {
                    id: flow
                    x: flowPreview.inset; y: flowPreview.inset
                    width: flowPreview.width - 2*x
                    spacing: 8 * flowPreview.ratio
                    Repeater {
                        model: panel.responsivePreview ? panel.orderedObjects().filter(function(o){return o.kind!=="Design Section"&&o.kind!=="Group"&&!o.hidden}) : []
                        delegate: Item {
                            id:previewLayer
                            required property var modelData
                            width: flow.width
                            height: Math.max(4, modelData.sh * panel.gridSpec.h) * flowPreview.ratio
                            rotation: modelData.angle
                            transform:[Matrix4x4 {matrix:Qt.matrix4x4(1,Math.tan(modelData.skew*Math.PI/180),0,0,Math.tan(modelData.skewY*Math.PI/180),1,0,0,0,0,1,0,0,0,0,1)},
                                Scale {origin.x:previewLayer.width/2;origin.y:previewLayer.height/2;xScale:modelData.flipX?-1:1;yScale:modelData.flipY?-1:1}]
                            Loader { anchors.fill:parent;active:modelData.kind!=="Icon"&&modelData.kind!=="Text"
                                sourceComponent:VectorShapeItem {styleData:modelData;unit:flowPreview.ratio}
                            }
                            VectorGlyph { anchors.fill:parent;visible:modelData.kind==="Icon";pathData:visible&&assetBackend?assetBackend.path(modelData.assetSvg):"";ink:modelData.tint;weight:modelData.stroke;filledPathData:visible&&assetBackend?assetBackend.filledPath(modelData.assetSvg):"" }
                            Loader {
                                anchors.fill:parent
                                active:modelData.kind==="Text"&&Math.abs(modelData.textCurve)>0
                                sourceComponent:CurvedTextItem {
                                    fill:modelData.tint;outline:modelData.outline;stroke:modelData.textStroke*flowPreview.ratio
                                    layoutSpec:JSON.stringify({text:modelData.caption,width:Math.max(1,previewLayer.width-2*modelData.padding*flowPreview.ratio),
                                        bend:modelData.textCurve*flowPreview.ratio,tracking:modelData.textTracking*flowPreview.ratio,x:modelData.padding*flowPreview.ratio,
                                        baseline:(modelData.padding+modelData.fontSize*.92)*flowPreview.ratio,fontSize:modelData.fontSize*flowPreview.ratio,
                                        family:modelData.family,weight:modelData.weight,italic:modelData.italic,leading:modelData.fontSize*modelData.leading/100*1.15*flowPreview.ratio,
                                        align:modelData.alignment,stroke:modelData.textStroke*flowPreview.ratio,wrap:!modelData.autoText})
                                }
                            }
                            Text {
                                anchors.fill: parent
                                anchors.margins: modelData.padding * flowPreview.ratio
                                visible: modelData.kind === "Text"&&!modelData.textCurve
                                text: modelData.caption; textFormat: Text.PlainText
                                font.pixelSize: Math.max(1, modelData.fontSize*flowPreview.ratio)
                                font.family: modelData.family; font.weight: modelData.weight; font.italic:modelData.italic; font.letterSpacing:modelData.textTracking*flowPreview.ratio; lineHeight: modelData.leading/100
                                color: modelData.tint; style:modelData.textStroke>0?Text.Outline:Text.Normal;styleColor:modelData.outline;wrapMode: Text.Wrap; clip: true
                            }
                        }
                    }
                }
            }
        }
        DragHandler {
            enabled: navigation.visible
            target: null
            acceptedButtons: panel.tool === "Hand" ? Qt.LeftButton | Qt.MiddleButton : Qt.MiddleButton
            onTranslationChanged: function(delta) { panel.panX += delta.x; panel.panY += delta.y }
        }
        PinchHandler {
            enabled: navigation.visible
            target: null
            onScaleChanged: function(delta) { panel.zoomAt(delta, centroid.position.x, centroid.position.y) }
        }
        WheelHandler {
            enabled: navigation.visible
            target: null
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: function(event) {
                const pixels = event.pixelDelta
                const angle = event.angleDelta
                if (!panel.responsivePreview && panel.contentHeightPx>panel.deviceHeight && !(event.modifiers & (Qt.ControlModifier | Qt.ShiftModifier)) && (pixels.y || angle.y)) {
                    const minimum=Math.min(0,viewport.height-(surface.bounds.y+surface.bounds.h+20)*panel.zoom)
                    panel.panY=Drawing.clamp(panel.panY+(pixels.y||angle.y/2),minimum,0)
                    event.accepted=true;return
                }
                if ((event.modifiers & Qt.ControlModifier) || (pixels.x === 0 && pixels.y === 0 && angle.x === 0 && !(event.modifiers & Qt.ShiftModifier))) {
                    panel.zoomAt(Math.exp((pixels.y || angle.y) / 480), event.x, event.y)
                } else {
                    const dx = pixels.x || angle.x / 3
                    const dy = pixels.y || angle.y / 3
                    panel.panX += dx + ((event.modifiers & Qt.ShiftModifier) ? dy : 0)
                    if (!(event.modifiers & Qt.ShiftModifier)) panel.panY += dy
                }
                event.accepted = true
            }
        }
    }
    // Extracted to PageHeightDialog.qml; `heightDialog` stays the public id.
    PageHeightDialog {
        id: heightDialog
        panel: panel
    }
    // Extracted to RotationDialog.qml; `rotationDialog` stays the public id.
    RotationDialog {
        id: rotationDialog
        panel: panel
        shapes: shapes
    }
    Menu {
        id:pickOrderMenu
        objectName:"pickOrderMenu"
        cascade:true
        property bool onObject:true
        // Cached in onAboutToShow: reading the function directly in `visible`
        // while `height` also depends on `visible` spins Qt's binding loop guard.
        property bool canMerge:false
        onAboutToShow:canMerge=panel.mergeCandidates(true).length>0
        MenuItem {text:"Actions…";visible:pickOrderMenu.onObject;height:visible?implicitHeight:0;enabled:panel.selectionRoots().length>0;onTriggered:panel.openLabelDialog()}
        MenuItem {text:"Copy";visible:pickOrderMenu.onObject;height:visible?implicitHeight:0;onTriggered:panel.copyObjects()}
        MenuItem {text:"Paste";enabled:!!objectClipboard&&objectClipboard.hasLayers;onTriggered:panel.pasteObjects()}
        MenuItem {text:"Duplicate";visible:pickOrderMenu.onObject;height:visible?implicitHeight:0;onTriggered:panel.duplicateObjects()}
        MenuSeparator {visible:pickOrderMenu.onObject;height:visible?implicitHeight:0}
        MenuItem {
            objectName:"merge-paths-menu-item";text:"Merge paths"
            visible:pickOrderMenu.onObject&&pickOrderMenu.canMerge;height:visible?implicitHeight:0
            onTriggered:panel.mergeSelection()
        }
        Menu {
            id:outlineSizeMenu
            title:"Outline"
            cascade:true
            enabled:pickOrderMenu.onObject&&panel.outlineTargets().length>0
            Instantiator {
                model:6
                delegate:MenuItem {
                    required property int index
                    readonly property int strokeWidth:index+1
                    text:strokeWidth+" px"
                    checkable:true
                    checked:{const targets=panel.outlineTargets();return targets.length>0&&targets.every(i=>Math.abs(panel.outlineWidth(shapes.get(i))-strokeWidth)<.01)}
                    onTriggered:panel.setOutlineSize(strokeWidth)
                }
                onObjectAdded:function(index,item){outlineSizeMenu.insertItem(index,item)}
                onObjectRemoved:function(index,item){outlineSizeMenu.removeItem(item)}
            }
        }
        Menu {
            id:rotationMenu
            title:"Rotation";cascade:true
            enabled:pickOrderMenu.onObject&&panel.rotationReference()>=0
            Instantiator {
                model:[0,45,90,135,180,-45,-90,-135]
                delegate:MenuItem {
                    required property real modelData
                    text:modelData+"°"
                    onTriggered:panel.rotateSelectionTo(modelData)
                }
                onObjectAdded:function(index,item){rotationMenu.insertItem(index,item)}
                onObjectRemoved:function(index,item){rotationMenu.removeItem(item)}
            }
            MenuSeparator {}
            MenuItem {text:"Custom angle…";onTriggered:Qt.callLater(rotationDialog.open)}
        }
        MenuItem {
            text:"Select template parts";objectName:"select-template-parts"
            visible:pickOrderMenu.onObject&&panel.templatePartIndices().length>1;height:visible?implicitHeight:0
            onTriggered:panel.selectTemplateParts()
        }
        MenuItem {text:"Group";visible:pickOrderMenu.onObject&&panel.selectionRoots().length>=2;height:visible?implicitHeight:0;onTriggered:panel.groupSelection()}
        MenuItem {text:"Ungroup";visible:pickOrderMenu.onObject&&panel.isGroupSelected();height:visible?implicitHeight:0;onTriggered:panel.ungroupSelection()}
        MenuSeparator { visible:pickOrderMenu.onObject&&(panel.selectionRoots().length>=2||panel.isGroupSelected());height:visible?implicitHeight:0 }
        MenuItem {text:"Bring to front";visible:pickOrderMenu.onObject;height:visible?implicitHeight:0;onTriggered:panel.orderSelection("front")}
        MenuItem {text:"Bring forward";visible:pickOrderMenu.onObject;height:visible?implicitHeight:0;onTriggered:panel.orderSelection("forward")}
        MenuItem {text:"Send backward";visible:pickOrderMenu.onObject;height:visible?implicitHeight:0;onTriggered:panel.orderSelection("backward")}
        MenuItem {text:"Send to back";visible:pickOrderMenu.onObject;height:visible?implicitHeight:0;onTriggered:panel.orderSelection("back")}
    }
    // Extracted to EditorMenuBar.qml; `mainMenu` stays the public id.
    EditorMenuBar {
        id: mainMenu
        panel: panel
        setup: setup
        projectOpen: projectOpen
        projectSave: projectSave
        sourceFolderDialog: sourceFolderDialog
        handoffExport: handoffExport
        // R1: the menu bar owns the top row — anchored to the top with its
        // natural height (the old absolute y:/height:23 band made quickBar
        // paint over File/Edit). quickBar anchors below and adapts to it.
        anchors.top: parent.top
        width: parent.width; visible: navigation.visible
    }
    ToolBar {
        id:quickBar
        anchors.top:mainMenu.bottom;width:parent.width;height:29;visible:navigation.visible
        background:Rectangle{color:panelTheme.panel;border.color:panelTheme.border}
        RowLayout {
            anchors.fill:parent;anchors.leftMargin:5;spacing:2
            StudioButton{objectName:"openProjectButton";iconName:"open";hint:"Open project";onClicked:projectOpen.open()}
            StudioButton{objectName:"saveProjectButton";iconName:"save";hint:"Save project";onClicked:projectSave.open()}
            StudioButton{objectName:"undoButton";iconName:"undo";hint:"Undo";enabled:panel.past.length>0;onClicked:panel.undo()}
            StudioButton{objectName:"redoButton";iconName:"redo";hint:"Redo";enabled:panel.future.length>0;onClicked:panel.redo()}
            Rectangle{width:1;height:17;color:panelTheme.border}
            StudioButton{text:Math.round(panel.zoom*100)+"%";hint:"Reset view";onClicked:panel.resetView()}
            StudioButton{text:"Snap to grid";iconName:"grid";active:panel.snapEnabled;onClicked:panel.snapEnabled=!panel.snapEnabled}
            StudioButton{text:"Templates";iconName:"templates";active:panel.templatesOpen;onClicked:panel.templatesOpen=!panel.templatesOpen}
            StudioButton{objectName:"assetsToolbarButton";text:"Assets";iconName:"assets";active:panel.dockOpen&&panel.dockTab===3;onClicked:{panel.assetPreviewsEnabled=true;panel.dockOpen=true;panel.dockTab=3}}
            StudioButton {
                id:fontButton;objectName:"googleFontsTopBar";text:"Fonts";iconName:"type";endIconName:"chevron-down";hint:"Browse and apply Google Font styles"
                visible:panel.selectionRoots().some(i=>shapes.get(i).kind==="Text")
                onVisibleChanged:if(!visible)fontPicker.close()
                onClicked:fontPicker.open()
                GoogleFontPicker {
                    id:fontPicker;x:Math.max(0,Math.min(fontButton.x,panel.width-width-8))-fontButton.x;y:fontButton.height+4
                    generation:panel.projectGeneration
                    canApply:panel.selectedIndices().some(i=>shapes.get(i).kind==="Text"&&!shapes.get(i).locked)
                    onApplyStyle:function(family,weight,italic){panel.chooseGoogleFont(family,weight,italic)}
                }
            }
            Item{Layout.fillWidth:true}
        }
    }
    // Extracted to NewPageDialog.qml; `pageDialog` stays the public id.
    NewPageDialog {
        id: pageDialog
        panel: panel
    }
    // Extracted to RenamePageDialog.qml; `pageRenameDialog` stays the public id.
    RenamePageDialog {
        id: pageRenameDialog
        panel: panel
    }
    Dialog {
        id:labelDialog;objectName:"itemLabelDialog";modal:true;anchors.centerIn:parent
        implicitWidth:Math.min(500,panel.width-24);implicitHeight:Math.min(650,panel.height-24)
        title:"Actions — "+(behaviourController?.activeLabel||behaviourController?.activeId||"nothing selected")
        standardButtons:Dialog.Ok|Dialog.Cancel
        property string sourceUid:""
        property var catalog:[]
        Binding {target:labelDialog.visible ? labelDialog.standardButton(Dialog.Ok) : null;property:"enabled";value:actionEditor.valid}
        onAccepted:{
            if(!actionEditor.valid)return
            panel.saveLabel(sourceUid,labelName.text,actionEditor.value(),elementBehaviour.value(),handoffPanel.value())
        }
        onRejected:panel.syncBehaviour()   // drop the live-bound visibility/motion draft
        contentItem:ColumnLayout {
            implicitWidth:Math.min(465,panel.width-36);implicitHeight:Math.min(550,panel.height-125)
            spacing:6
            Label {text:"Item name"}
            TextField {id:labelName;objectName:"itemLabelName";Layout.fillWidth:true;placeholderText:"Name shown in Objects and in target lists"}
            TabBar {
                id:actionTabs;objectName:"actionTabs";Layout.fillWidth:true
                TabButton {text:"Interaction"}
                TabButton {text:"Layout & states"}
                TabButton {text:"Handoff"}
            }
            StackLayout {
                currentIndex:actionTabs.currentIndex;Layout.fillWidth:true;Layout.fillHeight:true
                ScrollView {
                    Layout.fillWidth:true;Layout.fillHeight:true
                    contentWidth:availableWidth;clip:true;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
                    ActionEditor {
                        id:actionEditor;width:parent?parent.width:430
                        schema:JSON.parse(actionSchemaJson)      // context property set in backend.expose()
                        pages:labelDialog.catalog;activePage:panel.activePage;sourceUid:labelDialog.sourceUid
                    }
                }
                ScrollView {
                    Layout.fillWidth:true;Layout.fillHeight:true
                    contentWidth:availableWidth;clip:true;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
                    ElementBehaviour {id:elementBehaviour;width:parent?parent.width:430;live:behaviourController||({visibility:"visible",motionPreset:"",duration:600,set:function(){return false}})}
                }
                ScrollView {
                    Layout.fillWidth:true;Layout.fillHeight:true
                    contentWidth:availableWidth;clip:true;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
                    HandoffPanel {id:handoffPanel;pages:labelDialog.catalog;width:parent?parent.width:430}
                }
            }
            // Visible on every tab, so a problem is never hidden behind a disabled OK button.
            RowLayout {
                objectName:"actionProblem"
                visible:actionEditor.problem!==""
                Layout.fillWidth:true;spacing:6
                property alias text:problemLabel.text
                VectorGlyph {width:16;height:16;pathData:Glyphs.symbols.warning;ink:"#dc2626";weight:1.9}
                Label {id:problemLabel;text:actionEditor.problem;color:"#dc2626";wrapMode:Text.WordWrap;Layout.fillWidth:true}
            }
        }
    }
    Rectangle {
        id:documentBar
        anchors.top:propertyBar.bottom;width:parent.width;height:24;visible:navigation.visible;color:panelTheme.input
        Rectangle {x:26;y:2; width:Math.min(240,docLabel.implicitWidth+24);height:21;color:panelTheme.accent;border.color:panelTheme.accent_bright;radius:6
            Label{id:docLabel;anchors.fill:parent;anchors.leftMargin:9;anchors.rightMargin:9;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight;text:panel.projectName||"Untitled";color:panelTheme.editor;font.pixelSize:11}
        }
        Row {
            anchors.right:parent.right;anchors.rightMargin:10;anchors.verticalCenter:parent.verticalCenter;spacing:5
            ComboBox {objectName:"pageSelector";width:160;height:22;model:panel.pages;textRole:"name";currentIndex:panel.activePage;onActivated:index=>panel.switchPage(index);Accessible.name:"Active canvas page"}
            ComboBox {
                objectName:"pageFrameSize";width:128;height:22;textRole:"name";valueRole:"size"
                model:[{name:"Project default",size:0},{name:"Desktop · 1440",size:1440},{name:"Tablet · 768",size:768},{name:"Phone · 375",size:375},{name:"Phone · 390",size:390}]
                currentIndex:Math.max(0,indexOfValue(panel.framePreset));onActivated:panel.setFramePreset(currentValue)
                Accessible.name:"Canvas viewport preset"
            }
            StudioButton {text:"Page";iconName:"plus";hint:"Add a new canvas page";onClicked:pageDialog.open()}
            StudioButton {objectName:"renamePageButton";text:"Rename page";iconName:"rename";hint:"Rename the active canvas page";onClicked:pageRenameDialog.open()}
        }
    }
    ToolBar {
        id: propertyBar
        visible: navigation.visible
        width: parent.width
        anchors.top:quickBar.bottom
        height:33
        background: Rectangle { color:panelTheme.panel; Rectangle { anchors.bottom:parent.bottom;width:parent.width;height:1;color:panelTheme.border } }
        RowLayout {
            anchors.fill: parent; anchors.leftMargin:12;anchors.rightMargin:12;spacing:5
            ComboBox {
                visible:panel.tool==="Virtual Segment Delete"
                model:["Intersections + touches","Nodes + intersections"]
                currentIndex:panel.segmentBetweenNodes?1:0
                onActivated:panel.segmentBetweenNodes=currentIndex===1
                Accessible.name:"Segment boundaries"
            }
            Label {
                // The tool name is already on the toolbox button; only show the status so the bar fits at 1280px.
                visible:panel.tool==="Virtual Segment Delete";color:"#ececec";elide:Text.ElideRight
                Layout.maximumWidth:420
                text:panel.segmentPreview.length?panel.segmentPreview.length+" to delete":panel.segmentStatus||"Hover an outline or drag across segments"
            }
            Rectangle {
                // The stack also shows in the window title; only give it bar space when the bar is wide.
                visible: panel.width>1400&&panel.projectStack!==""; width: Math.min(140,badge.implicitWidth+14);height:24;radius:6;color:panelTheme.button
                Label { id:badge;anchors.fill:parent;anchors.leftMargin:7;anchors.rightMargin:7;verticalAlignment:Text.AlignVCenter;text:panel.projectStack;elide:Text.ElideRight;color:"#c7c7c7";font.pixelSize:11 }
            }
            Rectangle {
                // Honest capability badge: mobile projects export responsive web
                // at 390 px, not a native app.
                visible: panel.layoutMode==="Mobile app"
                width: Math.min(330,mobileBadge.implicitWidth+14);height:24;radius:6;color:panelTheme.button
                Label {
                    id:mobileBadge;anchors.fill:parent;anchors.leftMargin:7;anchors.rightMargin:7
                    verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight
                    text:"Mobile (390 px) — responsive web export; native mobile export coming soon"
                    color:"#c4b598";font.pixelSize:11
                }
            }
            RowLayout {
                visible:panel.tool==="Select"&&!panel.responsivePreview&&panel.selectedIndices().length>0
                spacing:4
                Repeater {
                    model:["x","y"]
                    delegate:RowLayout {
                        required property string modelData
                        spacing:3
                        Label {text:modelData.toUpperCase();color:"#ddd"}
                        TextField {
                            objectName:"position-"+modelData
                            readonly property real coordinate:panel.trackedPosition(modelData)
                            Layout.preferredWidth:66;Layout.preferredHeight:25
                            selectByMouse:true;font.pixelSize:11
                            Accessible.name:modelData.toUpperCase()+" position in canvas pixels"
                            ToolTip.visible:hovered;ToolTip.text:"Canvas position in pixels from the top-left"
                            validator:DoubleValidator {notation:DoubleValidator.StandardNotation;locale:"C"}
                            property bool edited:false
                            property string editUid:""
                            readonly property string currentUid:panel.selectedShape>=0&&panel.selectedShape<shapes.count?shapes.get(panel.selectedShape).uid:""
                            function sync(){text=Number(panel.trackedPosition(modelData).toFixed(3)).toString()}
                            Component.onCompleted:sync()
                            onCoordinateChanged:if(!edited)sync()
                            onCurrentUidChanged:{edited=false;sync()}
                            onTextEdited:{if(!edited)editUid=currentUid;edited=true}
                            onEditingFinished:{
                                const apply=edited&&editUid===currentUid&&acceptableInput, next=Number(text)
                                edited=false
                                if(apply)panel.placeSelection(modelData,next)
                                sync()
                            }
                            Keys.onEscapePressed:function(event){edited=false;sync();focus=false;event.accepted=true}
                        }
                    }
                }
                Label {text:"px";color:"#aaa"}
            }
            Item { Layout.fillWidth: true }
            TextField {
                visible: panel.selectedShape >= 0 && shapes.get(panel.selectedShape).kind === "Text"
                text: visible ? shapes.get(panel.selectedShape).caption : ""
                placeholderText: "Edit text"
                Layout.maximumWidth: 96
                onTextEdited: if (panel.selectedShape >= 0) panel.change(panel.selectedShape, "caption", text)
            }
            ComboBox {
                visible: !panel.responsivePreview && panel.selectedShape >= 0 && shapes.get(panel.selectedShape).kind === "Text"
                model: [0, 4, 8, 12, 16, 24, 32, 48]
                currentIndex: visible ? model.indexOf(shapes.get(panel.selectedShape).padding) : 2
                displayText: "Padding: " + currentText + " px"
                Accessible.name: "Text box padding"
                onActivated: if (panel.selectedShape >= 0) panel.change(panel.selectedShape, "padding", model[currentIndex])
            }
            StudioButton { text:panel.layoutMode==="Mobile app"?"Mobile edit":"Web"; active:!panel.responsivePreview; onClicked:panel.responsivePreview=false }
            StudioButton { text:"Mobile preview"; active:panel.responsivePreview; onClicked:panel.responsivePreview=true }
            StudioButton { visible:!panel.responsivePreview;text:"Page height";onClicked:heightDialog.open() }
            StudioButton { text:"Guides"; onClicked:guidesMenu.open()
                Menu { id:guidesMenu
                    MenuItem { text:"Column guides";checkable:true;checked:panel.showColumns;onToggled:panel.showColumns=checked }
                    MenuItem { text:"Baseline guides";checkable:true;checked:panel.showBaseline;onToggled:panel.showBaseline=checked }
                    MenuItem { text:"Wireframe mode";checkable:true;checked:panel.wireframeMode;onToggled:panel.wireframeMode=checked }
                }
            }
            StudioButton { text:"Wireframe";active:panel.wireframeMode
                hint:"Toggle wireframe mode: structural outlines, labels and action badges"
                onClicked:panel.wireframeMode=!panel.wireframeMode }


            SpinBox {
                visible: panel.tool==="Rectangle"
                from:0;to:240;value:panel.rectangleRadius;editable:true
                Accessible.name:"Rectangle corner radius"; ToolTip.visible:hovered; ToolTip.text:"Corner radius in px"
                onValueModified: panel.rectangleRadius=value
            }
            CheckBox {
                visible: panel.tool==="Rectangle"
                text:"Vector nodes";checked:panel.rectangleAsPath;onToggled:panel.rectangleAsPath=checked
            }
            StudioButton {text:panel.selectedShape>=0&&shapes.get(panel.selectedShape).paragraphText?"Paragraph text":"Artistic text";visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Text"&&!shapes.get(panel.selectedShape).templateNode
                hint:"Switch between a fixed paragraph frame and artistic text";onClicked:panel.setTextMode(!shapes.get(panel.selectedShape).paragraphText)}
            SpinBox {visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Text";from:1;to:512;editable:true
                value:visible?Math.round(shapes.get(panel.selectedShape).fontSize):16;Accessible.name:"Text size";onValueModified:panel.change(panel.selectedShape,"fontSize",value)}
            StudioButton {iconName:"bold";hint:"Bold text";visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Text"
                active:visible&&shapes.get(panel.selectedShape).weight>=700;onClicked:panel.change(panel.selectedShape,"weight",active?400:700)}
            StudioButton {iconName:"italic";hint:"Italic text";visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Text"
                active:visible&&shapes.get(panel.selectedShape).italic;onClicked:panel.change(panel.selectedShape,"italic",!active)}
            StudioButton {text:"Fit text";iconName:"fit";hint:"Fit the box closely around the selected text";visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Text"&&!shapes.get(panel.selectedShape).templateNode
                onClicked:{const i=panel.selectedShape,before=panel.snapshot();shapes.set(i,{padding:0,autoText:true,paragraphText:false});panel.fitPointText(i);panel.record(before)} }
            StudioButton {text:panel.freehandPick?"Lasso pick":"Box pick";iconName:panel.freehandPick?"lasso":"frame";hint:"Switch between rectangular and freehand selection";visible:panel.tool==="Select";onClicked:panel.pickMode(!panel.freehandPick)}
            StudioButton {text:"Apply crop";iconName:"crop";visible:panel.tool==="Crop";enabled:panel.cropComposable();onClicked:panel.applyCrop()}
            Row {visible:panel.tool==="Zoom";spacing:2
                StudioButton {objectName:"zoomInMode";iconName:"plus";hint:"Zoom in on click";active:panel.zoomModeIn;onClicked:panel.zoomModeIn=true}
                StudioButton {objectName:"zoomOutMode";iconName:"minus";hint:"Zoom out on click";active:!panel.zoomModeIn;onClicked:panel.zoomModeIn=false}
            }
            StudioButton {text:"Ellipse mode";visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Ellipse";onClicked:ellipseModes.open()
                Menu {id:ellipseModes
                    Repeater {model:["Ellipse","Arc","Pie"];delegate:MenuItem {required property string modelData;text:modelData;onTriggered:panel.change(panel.selectedShape,"ellipseMode",modelData)}}
                    MenuItem {text:"Reverse arc direction";onTriggered:panel.change(panel.selectedShape,"arcSweep",-shapes.get(panel.selectedShape).arcSweep)}
                }
            }
            SpinBox {visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Ellipse"&&shapes.get(panel.selectedShape).ellipseMode!=="Ellipse";from:0;to:359;editable:true;value:visible?shapes.get(panel.selectedShape).arcStart:0;Accessible.name:"Arc start angle";onValueModified:panel.change(panel.selectedShape,"arcStart",value)}
            SpinBox {visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Ellipse"&&shapes.get(panel.selectedShape).ellipseMode!=="Ellipse";from:-359;to:359;editable:true;value:visible?shapes.get(panel.selectedShape).arcSweep:90;Accessible.name:"Arc sweep angle";onValueModified:panel.change(panel.selectedShape,"arcSweep",value)}
            StudioButton {text:"Sides: "+(panel.polygonSidesTick,panel.selectedShape>=0?shapes.get(panel.selectedShape).sides:5);endIconName:"chevron-down";objectName:"polygonSidesButton";Accessible.name:"Polygon sides";visible:panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Polygon";onClicked:polygonSides.open()
                Menu {id:polygonSides;objectName:"polygonSidesMenu"
                    Instantiator {
                        model:[3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24]
                        // implicitHeight: 22 entries must fit the 800px window
                        // without scrolling (40px defaults overflow by 80px).
                        delegate:MenuItem {required property real modelData;objectName:"polygonSide"+modelData;text:String(modelData);implicitHeight:32;onTriggered:{panel.change(panel.selectedShape,"sides",modelData);panel.polygonSidesTick++}}
                        onObjectAdded:function(index,item){polygonSides.insertItem(index,item)}
                        onObjectRemoved:function(index,item){polygonSides.removeItem(item)}
                    }
                }
            }
            StudioButton {
                text:"Straighten";hint:"Reset the selected text to a straight baseline"
                visible:panel.tool==="Shape"&&panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Text"
                enabled:visible&&Math.abs(shapes.get(panel.selectedShape).textCurve)>0&&!shapes.get(panel.selectedShape).locked
                onClicked:{panel.change(panel.selectedShape,"textCurve",0);panel.pickRevision++}
            }
            StudioButton {
                text:"Reset spacing";hint:"Reset letter spacing without changing the bend"
                visible:panel.tool==="Shape"&&panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Text"
                enabled:visible&&shapes.get(panel.selectedShape).textTracking!==0&&!shapes.get(panel.selectedShape).locked
                onClicked:panel.change(panel.selectedShape,"textTracking",0)
            }
            StudioButton {text:"Segment";visible:panel.tool==="Shape"&&panel.selectedNodes.length>=2;onClicked:segmentMenu.open()
                Menu {id:segmentMenu
                    MenuItem{text:"To curve";onTriggered:panel.changeSegments(true)}
                    MenuItem{text:"To line";onTriggered:panel.changeSegments(false)}
                }
            }
            StudioButton {text:"Path";visible:panel.tool==="Shape"&&panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Path";onClicked:pathMenu.open()
                Menu {id:pathMenu
                    MenuItem{text:"Insert point";enabled:panel.activeNode>=0;onTriggered:panel.insertPathNode()}
                    MenuItem{text:"Delete point";enabled:panel.selectedNodes.length>0;onTriggered:panel.erase()}
                    MenuItem{text:panel.selectedShape>=0&&shapes.get(panel.selectedShape).closed?"Open path":"Close path";onTriggered:panel.togglePathClosed()}
                }
            }
            StudioButton {text:"Reverse curve";visible:panel.tool==="Shape"&&panel.selectedShape>=0&&shapes.get(panel.selectedShape).kind==="Path";onClicked:panel.reverseCurve()}
            StudioButton {
                objectName:"mirror-horizontal-button";hint:"Mirror horizontally"
                visible:panel.tool==="Select"&&!panel.responsivePreview&&panel.selectedIndices().length>0
                iconName:"mirror-horizontal";iconSize:18
                onClicked:panel.mirrorSelection(true)
            }
            StudioButton {
                objectName:"mirror-vertical-button";hint:"Mirror vertically"
                visible:panel.tool==="Select"&&!panel.responsivePreview&&panel.selectedIndices().length>0
                iconName:"mirror-vertical";iconSize:18
                onClicked:panel.mirrorSelection(false)
            }
            StudioButton { text:pointer.transformMode?"Rotate / Skew":"Resize";hint:"Switch between resize and rotation handles";active:pointer.transformMode;visible:panel.tool==="Select"&&panel.selectedShape>=0&&!panel.responsivePreview;onClicked:pointer.transformMode=!pointer.transformMode }
            StudioButton {
                iconName:"pen"
                readonly property bool hasSelection:panel.selectedShape>=0&&panel.selectedShape<shapes.count
                readonly property string selectedKind:hasSelection?shapes.get(panel.selectedShape).kind:""
                text:selectedKind==="Icon"?"Icon to paths":"To curves"
                visible:panel.tool==="Shape"||panel.tool==="Select"||panel.tool==="Virtual Segment Delete"&&hasSelection&&selectedKind==="Icon"
                enabled:hasSelection&&!shapes.get(panel.selectedShape).locked&&selectedKind!=="Text"
                onClicked:panel.convertSelection()
            }
            ComboBox { visible: panel.tool==="Shape" && panel.activeNode>=0; model:["Node type","corner","smooth","symmetrical"]; onActivated: if(currentIndex>0) {panel.setNodeType(currentText);currentIndex=0} }
            StudioButton { text: "Delete"; iconName:"delete"; enabled: panel.selectedShape >= 0; onClicked: panel.erase() }
        }
    }
    Pane {
        id: toolbox
        visible: navigation.visible
        width:29; padding:2
        anchors.top:documentBar.bottom; anchors.bottom:navigation.top
        background:Rectangle {color:panelTheme.panel;Rectangle{anchors.right:parent.right;width:1;height:parent.height;color:panelTheme.border}}
        // R2 pagination state: one clamped offset in [0, railMax]; the
        // step/clamp math lives in toolrail_pager.js (Pager.*) and is node-tested.
        property real railOffset:0
        readonly property real railMax:Pager.maxOffset(railCol.height,railView.height)
        function railStep(dir){railOffset=Pager.stepOffset(railOffset,railMax,railView.height,dir)}
        onRailMaxChanged:{railOffset=Pager.clampOffset(railOffset,railMax)}
        contentItem:Item {
            id:railView
            clip:true
            Column {
                id:railCol
                width:24;spacing:2
                y:-toolbox.railOffset
                Behavior on y{NumberAnimation{duration:150}}
                Repeater {
                    model:[
                        [["Select"],["Shape"],["Frame","Section","Design Section"],["Section","Frame","Design Section"],["Design Section","Frame","Section"]],
                        [["Rectangle"],["Ellipse"],["Polygon"]],
                        [["Pen"]],
                        [["Virtual Segment Delete"],["Crop","Eraser"],["Eraser","Crop"]],
                        [["Text"],["Zoom","Hand"],["Hand","Zoom"]]
                    ]
                    delegate:Column {
                        id:group
                        required property var modelData
                        width:24;spacing:2
                        Repeater {
                            model:group.modelData
                            delegate:ToolFamily {
                                required property var modelData
                                tools:modelData
                                activeTool:panel.tool
                                onToolChosen:function(name){if(name==="Select")panel.pickMode(false);else panel.tool=name}
                            }
                        }
                        Rectangle { width:20;height:1;anchors.horizontalCenter:parent.horizontalCenter;color:panelTheme.border }
                    }
                }
            }
            // ▲ at the rail's top edge — returns once the list is stepped away
            // from the top; clicking steps back up one viewport page.
            Label {
                objectName:"toolRailPageUp"
                anchors.top:parent.top;anchors.horizontalCenter:parent.horizontalCenter
                width:22;height:16;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                font.pixelSize:9;color:panelTheme.fg_bright
                background:Rectangle{color:panelTheme.panel;opacity:0.92}
                text:"▲"
                visible:Pager.canPageUp(toolbox.railOffset)
                MouseArea{anchors.fill:parent;onClicked:toolbox.railStep(-1)}
            }
            // ▼ at the rail's bottom edge — visible only while content
            // overflows below; clicking steps down one viewport page.
            Label {
                objectName:"toolRailPageDown"
                anchors.bottom:parent.bottom;anchors.horizontalCenter:parent.horizontalCenter
                width:22;height:16;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                font.pixelSize:9;color:panelTheme.fg_bright
                background:Rectangle{color:panelTheme.panel;opacity:0.92}
                text:"▼"
                visible:Pager.canPageDown(toolbox.railOffset,toolbox.railMax)
                MouseArea{anchors.fill:parent;onClicked:toolbox.railStep(1)}
            }
        }
    }
    TemplatesDock {
        id:templatesDock
        objectName:"templatesDock"
        width:188; visible:navigation.visible&&panel.templatesOpen
        anchors.left:toolbox.right;anchors.top:documentBar.bottom;anchors.bottom:navigation.top
        onInsertTemplate:function(key){panel.addTemplate(key,-1,-1)}
        onCloseRequested:panel.templatesOpen=false
    }
    Pane {
        id:swatchRail
        visible:navigation.visible;width:29;padding:3
        anchors.right:parent.right;anchors.top:documentBar.bottom;anchors.bottom:navigation.top
        background:Rectangle{color:panelTheme.editor;border.color:panelTheme.border}
        Column {
            anchors.fill:parent;spacing:3
            PaletteSwatch { width:22;height:22;swatch:"none";onApplied:function(outline){panel.applySwatch(swatch,outline)} }
            ScrollView {
                width:parent.width;height:Math.max(0,parent.height-25)
                contentWidth:availableWidth;ScrollBar.horizontal.policy:ScrollBar.AlwaysOff
                Column {
                    width:22;spacing:1
                    Repeater {
                        model:panel.swatches.slice(1)
                        delegate:PaletteSwatch {
                            required property string modelData
                            width:22;height:22;swatch:modelData
                            onApplied:function(outline){panel.applySwatch(swatch,outline)}
                        }
                    }
                }
            }
        }
    }
    Pane {
        id:layers
        visible:navigation.visible && panel.dockOpen
        width:232; padding:11
        anchors.right:swatchRail.left; anchors.top:documentBar.bottom; anchors.bottom:navigation.top
        background:Rectangle {color:panelTheme.panel;Rectangle{width:1;height:parent.height;color:panelTheme.border}}
        TabBar {
            id:dockTabs
            width:parent.width;height:25;currentIndex:panel.dockTab;spacing:2
            background:Rectangle{color:panelTheme.editor;radius:6;border.color:panelTheme.border}
            onCurrentIndexChanged:if(currentIndex>=0)panel.dockTab=currentIndex
            DockTab{text:"Learn"}
            DockTab{text:"Properties"}
            DockTab{text:"Objects"}
            DockTab{objectName:"assetsDockTab";text:"Assets";onClicked:panel.assetPreviewsEnabled=true}
        }
        AssetsDock {
            objectName:"assetsDock"
            anchors.top:dockTabs.bottom;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;anchors.topMargin:8
            visible:panel.dockTab===3
            active:panel.visible&&navigation.visible&&panel.dockOpen&&panel.dockTab===3&&!panel.isClosing
            networkEnabled:panel.assetPreviewsEnabled
            onRequestPreviews:panel.assetPreviewsEnabled=true
            onApplyMotion:function(preset){panel.applyMotionPreset(preset,panel.selectedShape)}
        }
        ColumnLayout {
            anchors.top:dockTabs.bottom;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom
            anchors.topMargin:8;visible:panel.dockTab<2
            Label {text:panel.dockTab===0?"Tool hints":"Selection";font.bold:true}
            Label {
                Layout.fillWidth:true;wrapMode:Text.WordWrap
                text:panel.panelHintText()
            }
            ColumnLayout {
                id:live;Layout.fillWidth:true;spacing:5;visible:panel.dockTab===1
                readonly property var triggerModel:JSON.parse(behaviourController?.triggers()||"[]")
                readonly property var actionModel:JSON.parse(behaviourController?.actions()||"[]")
                readonly property var positionModel:JSON.parse(behaviourController?.positionOptions()||"[]")
                readonly property var visibilityModel:JSON.parse(behaviourController?.visibilityOptions()||"[]")
                readonly property var motionModel:JSON.parse(behaviourController?.motionPresets()||"[]").map(function(m){return {id:m[1],name:m[0]}})
                readonly property var pagesModel:panel.pages.map(function(p){return {id:p.id,name:p.name}})
                // ``targets()`` depends on controller state *and* the page model,
                // so it is refreshed imperatively. A ``readonly property var``
                // with an object initializer evaluates exactly once, and a
                // binding that calls ``panel.allPages()`` rebuilds fresh page
                // objects on every pass — which is what produced the
                // "Binding loop detected for property itemModel" warning.
                property var itemModel:[]
                function refreshItemModel(){
                    live.itemModel=JSON.parse(behaviourController?.targets(JSON.stringify(panel.allPages()))||"[]")
                }
                Component.onCompleted:refreshItemModel()
                Connections {
                    target:behaviourController
                    function onStateChanged(){live.refreshItemModel()}
                }
                // The target list is page-scoped, so a page/model change must
                // refresh it too (``pickRevision`` bumps on every selection and
                // scene mutation).
                Connections {
                    target:panel
                    function onPickRevisionChanged(){live.refreshItemModel()}
                }
                readonly property var selectedAction:actionModel.find(function(a){return a.id===behaviourController?.targetType})||{target:""}
                Label {
                    objectName:"livePreviewSummary";Layout.fillWidth:true;wrapMode:Text.WordWrap
                    text:panel.livePreviewText||"Selection preview appears here once something is selected."
                    color:"#b2b1b8";font.pixelSize:11
                }
                Label {text:"Action & behaviour";font.bold:true}
                Label {
                    objectName:"behaviourSummary";Layout.fillWidth:true;wrapMode:Text.WordWrap
                    text:!behaviourController?.summary?"Nothing wired yet — pick an action, behaviour or motion below.":behaviourController.summary
                }
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:"When"} ComboBox{objectName:"liveTrigger";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:live.triggerModel;currentIndex:Math.max(0,live.triggerModel.findIndex(function(t){return t.id===behaviourController?.trigger}))
                        onActivated:panel.commitBehaviour("trigger",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:"Do"} ComboBox{objectName:"liveAction";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:live.actionModel;currentIndex:Math.max(0,live.actionModel.findIndex(function(a){return a.id===behaviourController?.targetType}))
                        onActivated:panel.commitBehaviour("targetType",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true;visible:live.selectedAction.target==="page"||live.selectedAction.target==="pageItem"
                    Label{text:"Page"} ComboBox{objectName:"liveTargetPage";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:live.pagesModel;currentIndex:Math.max(0,live.pagesModel.findIndex(function(p){return p.id===behaviourController?.targetPageId}))
                        onActivated:panel.commitBehaviour("targetPageId",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true;visible:(live.selectedAction.target==="item"||live.selectedAction.target==="pageItem")&&live.itemModel.length>0
                    Label{text:"Item"} ComboBox{objectName:"liveTargetItem";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:live.itemModel;currentIndex:Math.max(0,live.itemModel.findIndex(function(o){return o.id===behaviourController?.targetId}))
                        onActivated:panel.commitBehaviour("targetId",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:"Position"} ComboBox{objectName:"livePosition";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:live.positionModel;currentIndex:Math.max(0,live.positionModel.findIndex(function(p){return p.id===behaviourController?.position}))
                        onActivated:panel.commitBehaviour("position",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true;visible:behaviourController?.position==="sticky"
                    Label{text:"Edge"} ComboBox{objectName:"liveStickyEdge";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:[{id:"top",name:"Pin at the top"},{id:"bottom",name:"Pin at the bottom"}]
                        currentIndex:behaviourController?.edge==="bottom"?1:0
                        onActivated:panel.commitBehaviour("edge",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true;visible:behaviourController?.position==="sticky"
                    Label{text:"Inset"} SpinBox{objectName:"liveStickyInset";Layout.fillWidth:true;from:0;to:999;editable:true
                        value:behaviourController?.inset||0;onValueModified:panel.commitBehaviour("inset",value)}
                }
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:"Visibility"} ComboBox{objectName:"liveVisibility";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:live.visibilityModel;currentIndex:Math.max(0,live.visibilityModel.findIndex(function(v){return v.id===behaviourController?.visibility}))
                        onActivated:panel.commitBehaviour("visibility",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true
                    Label{text:"Motion"} ComboBox{objectName:"liveMotion";Layout.fillWidth:true;textRole:"name";valueRole:"id"
                        model:live.motionModel;currentIndex:Math.max(0,live.motionModel.findIndex(function(m){return m.id===behaviourController?.motionPreset}))
                        onActivated:panel.commitBehaviour("motionPreset",currentValue)}
                }
                RowLayout {
                    Layout.fillWidth:true;visible:!!behaviourController?.motionPreset
                    Label{text:"Duration"} SpinBox{objectName:"liveDuration";Layout.fillWidth:true;from:0;to:10000;editable:true
                        value:behaviourController?.duration||0;onValueModified:panel.commitBehaviour("duration",value)}
                }
                StudioButton {text:"Actions…";iconName:"actions";hint:"Open the full Actions editor for this item";enabled:panel.selectedShape>=0;onClicked:panel.openLabelDialog()}
            }
            StudioButton {visible:panel.dockTab===1;text:"Open inspector…";iconName:"inspector";enabled:panel.selectedShape>=0;onClicked:panel.openInspector()}
            StudioButton {visible:panel.dockTab===1;text:"Layer settings…";iconName:"layers";enabled:panel.selectedShape>=0;onClicked:{layerSettings.values=Tools.copy(shapes.get(panel.selectedShape));layerSettings.open()}}
            StudioButton {visible:panel.dockTab===0;text:"Show objects";iconName:"layers";onClicked:panel.dockTab=2}
            Item {Layout.fillHeight:true}
        }
        ColumnLayout {
            anchors.top:dockTabs.bottom;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;anchors.topMargin:7;spacing:6;visible:panel.dockTab===2
            RowLayout {
                Layout.fillWidth:true
                Label {text:"Layers";font.bold:true;font.pixelSize:14;color:"#e7e7e7"}
                Item {Layout.fillWidth:true}
                StudioButton {objectName:"layerUndoButton";iconName:"undo";hint:"Undo";enabled:panel.past.length>0;onClicked:panel.undo()}
                StudioButton {objectName:"layerRedoButton";iconName:"redo";hint:"Redo";enabled:panel.future.length>0;onClicked:panel.redo()}
            }
            Rectangle {
                Layout.fillWidth:true;Layout.fillHeight:true;color:panelTheme.input;border.color:panelTheme.border;radius:8
                Label {anchors.centerIn:parent;visible:!shapes.count;text:"No layers yet";color:"#b3b3b3";font.pixelSize:12}
                ListView {
                    id:layerList
                    anchors.fill:parent;anchors.margins:5;clip:true;spacing:3;model:shapes
                    ScrollBar.vertical:ScrollBar{}
                    delegate:ItemDelegate {
                        id:layerRow
                        objectName:"layerRow-"+(model.uid||index)
                        width:layerList.width;height:32
                        readonly property bool nested:!!(model.parentUid||model.groupUid)
                        text:(model.label||model.kind)+(model.hidden?"  · hidden":"")
                        contentItem:RowLayout {
                            spacing:4
                            VectorGlyph {objectName:"layerNestedIcon";visible:layerRow.nested;width:14;height:14;pathData:Glyphs.symbols["corner-down-right"];ink:panelTheme.fg_dim;weight:1.8;Layout.alignment:Qt.AlignVCenter}
                            Label {text:layerRow.text;font:layerRow.font;color:layerRow.palette.text;elide:Text.ElideRight;Layout.fillWidth:true;verticalAlignment:Text.AlignVCenter}
                        }
                        highlighted:panel.selectedShape===index||panel.selection.includes(index)
                        background:Rectangle{radius:5;color:highlighted?panelTheme.accent_hover:hovered?panelTheme.hover:panelTheme.panel;border.width:highlighted?1:0;border.color:panelTheme.accent}
                        onClicked:{panel.selection=[index];panel.selectedShape=index;panel.selectedNodes=[]}
                    }
                }
            }
            Rectangle {
                Layout.fillWidth:true; implicitHeight:72;radius:8;color:panelTheme.input;border.color:panelTheme.border
                ColumnLayout {
                    anchors.fill:parent;anchors.margins:8;spacing:2
                    Label {text:"Selected layer";font.bold:true;color:"#c7c7c7";font.pixelSize:11}
                    RowLayout {
                        StudioButton {text:"Layer settings";iconName:"layers";enabled:panel.selectedShape>=0;onClicked:{layerSettings.values=Tools.copy(shapes.get(panel.selectedShape));layerSettings.open()}}
                        StudioButton {text:"Inspector";iconName:"inspector";enabled:panel.selectedShape>=0;onClicked:{inspector.values=Tools.copy(shapes.get(panel.selectedShape));inspector.open()}}
                    }
                }
            }
            RowLayout {
                Layout.fillWidth:true
                StudioButton {text:"Open";iconName:"open";hint:"Open project";onClicked:projectOpen.open()}
                StudioButton {text:"Save";iconName:"save";hint:"Save project";onClicked:projectSave.open()}
                Item {Layout.fillWidth:true}
                StudioButton {text:"Order";iconName:"order";endIconName:"chevron-down";enabled:panel.selectedShape>=0;onClicked:orderMenu.open()
                    Menu {id:orderMenu
                        MenuItem {text:"Bring to front";onTriggered:panel.orderSelection("front")}
                        MenuItem {text:"Bring forward";onTriggered:panel.orderSelection("forward")}
                        MenuItem {text:"Send backward";onTriggered:panel.orderSelection("backward")}
                        MenuItem {text:"Send to back";onTriggered:panel.orderSelection("back")}
                    }
                }
            }
        }
    }
    Dialog {
        id: layerSettings
        implicitWidth: 390
        title: "Layer settings"; modal: true; anchors.centerIn: parent
        standardButtons: Dialog.Close
        property var values: ({})
        contentItem: ColumnLayout {
            TextField { text: layerSettings.values.label || ""; placeholderText: "Layer name"; onEditingFinished: if(panel.selectedShape>=0) panel.change(panel.selectedShape,"label",text) }
            CheckBox { text: "Hidden"; checked: !!layerSettings.values.hidden; onToggled: panel.change(panel.selectedShape,"hidden",checked) }
            CheckBox { objectName: "layerMobileHidden"; text: "Hidden on mobile"; checked: !!layerSettings.values.mobileHidden; onToggled: panel.change(panel.selectedShape,"mobileHidden",checked) }
            CheckBox { text: "Lock on canvas"; checked: !!layerSettings.values.locked; onToggled: panel.change(panel.selectedShape,"locked",checked) }
            Label { text: "Parent frame or design section" }
            ComboBox {
                Layout.fillWidth: true
                textRole: "name"; valueRole: "uid"
                model: !layerSettings.visible ? [] : [{name:"Canvas",uid:""}].concat(panel.nodes().filter(function(o){return ["Frame","Design Section"].includes(o.kind) && o.uid!==layerSettings.values.uid}).map(function(o){return {name:o.label+" ("+o.uid+")",uid:o.uid}}))
                currentIndex: Math.max(0,indexOfValue(layerSettings.values.parentUid || ""))
                onActivated: panel.reparent(panel.selectedShape,currentValue)
            }
            Repeater {
                model: [["flow","Desktop layout",["Column","Row","Grid"]],["mobileFlow","Mobile layout",["Inherit","Column","Row","Grid"]],["semantic","HTML tag",["Auto","div","section","nav","article","aside","h1","h2","h3","p","span"]]]
                delegate: RowLayout {
                    required property var modelData
                    Label { text: modelData[1] }
                    ComboBox { model: modelData[2]; currentIndex: Math.max(0,model.indexOf(layerSettings.values[modelData[0]])); onActivated: panel.change(panel.selectedShape,modelData[0],currentText) }
                }
            }
            Repeater {
                model: [["gap","Gap (4 px units)",0,24],["mobileGap","Mobile gap (4 px units)",0,24],["padding","Padding (4 px units)",0,24],["columns","Grid columns",1,12]]
                delegate: RowLayout {
                    required property var modelData
                    readonly property int unit: modelData[0] === "columns" ? 1 : 4
                    Label { text: modelData[1] }
                    SpinBox { objectName: "layer-"+modelData[0]; from: modelData[2]; to: modelData[3]; value: (layerSettings.values[modelData[0]] || 0)/unit; onValueModified: panel.change(panel.selectedShape,modelData[0],value*unit) }
                }
            }
        }
    }
    ToolBar {
        id: navigation
        anchors.bottom: parent.bottom
        width: parent.width
        visible: panel.layoutMode !== ""
        height:31
        background:Rectangle {color:panelTheme.panel;Rectangle{width:parent.width;height:1;color:panelTheme.border}}
        RowLayout {
            anchors.fill:parent;anchors.leftMargin:12;anchors.rightMargin:12;spacing:7
            StudioButton {objectName:"activePageChip";text:panel.pages[panel.activePage]?panel.pages[panel.activePage].name:"Page 1";active:true;hint:"Current page · click to rename";onClicked:pageRenameDialog.open()}
            Label {text:"Zoom";font.pixelSize:11;color:"#bdbdbd"}
            Rectangle {
                implicitWidth:114;implicitHeight:30;radius:6;border.color:panelTheme.border;color:panelTheme.input
                RowLayout {
                    anchors.centerIn:parent;spacing:0
                    StudioButton {objectName:"zoomOutButton";iconName:"minus";hint:"Zoom out";onClicked:panel.zoomAt(.8,viewport.width/2,viewport.height/2)}
                    StudioButton {text:Math.round(panel.zoom*100)+"%";hint:"Reset view";onClicked:panel.resetView()}
                    StudioButton {objectName:"zoomInButton";iconName:"plus";hint:"Zoom in";onClicked:panel.zoomAt(1.25,viewport.width/2,viewport.height/2)}
                }
            }
            Label {text:panel.rotationSnapAngle>=0?"Rotation snapped · "+panel.rotationSnapAngle+"°":panel.exportMessage || panel.tool; font.pixelSize:11;color:"#bcbcbc"}
            Item {Layout.fillWidth:true}
            Label {text:panel.selectedShape>=0&&!panel.responsivePreview?"Nudge · 4px":"Pan";font.pixelSize:11;color:"#bdbdbd"}
            Rectangle {
                implicitWidth:132;implicitHeight:30;radius:6;border.color:panelTheme.border;color:panelTheme.input
                RowLayout {
                    anchors.centerIn:parent;spacing:0
                    StudioButton {objectName:"nudgeLeftButton";iconName:"arrow-left";hint:"Move left";onClicked:panel.nudge(-4,0)}
                    StudioButton {objectName:"nudgeUpButton";iconName:"arrow-up";hint:"Move up";onClicked:panel.nudge(0,-4)}
                    StudioButton {objectName:"nudgeDownButton";iconName:"arrow-down";hint:"Move down";onClicked:panel.nudge(0,4)}
                    StudioButton {objectName:"nudgeRightButton";iconName:"arrow-right";hint:"Move right";onClicked:panel.nudge(4,0)}
                }
            }
        }
    }
    property string layoutMode: ""
    property string projectName: ""
    property string projectStack: ""
    property bool staticNoJs: false
    Component.onCompleted: {
        if(assetBackend&&typeof assetBackend.setFontGeneration==="function")assetBackend.setFontGeneration(projectGeneration)
        if (typeof startGeometry !== "undefined" && startGeometry.length === 4) {
            x = startGeometry[0]; y = startGeometry[1]
            width = startGeometry[2]; height = startGeometry[3]
        }
        if (typeof initialProject !== "undefined" && initialProject) openProjectPath(initialProject)
        if (typeof showProjectSetup !== "undefined" && showProjectSetup && (typeof initialProject === "undefined" || !initialProject)) setup.open()
        reveal()
    }

    // Extracted to ProjectSetupDialog.qml; `setup` stays the public id.
    ProjectSetupDialog {
        id: setup
        panel: panel
    }
}
