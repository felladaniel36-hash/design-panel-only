.pragma library
.import "vector.js" as Vector
.import "panel_helpers.js" as Helpers
var defaults = { templateNode:false,templateUid:"",companionUid:"",caption:"",padding:0,tint:"#111111",iconInset:0,iconSide:"",textStroke:0,textCurve:0,textTracking:0,autoText:false,paragraphText:false,italic:false,ellipseMode:"Ellipse",arcStart:0,arcSweep:90,canvasHidden:false,uiType:"",uiLabel:"",uiFill:"", assetSvg:"",assetName:"",assetProvider:"",fontSource:"",event:{},behaviour:{},handoff:{},eventJson:"{}",behaviourJson:"{}",handoffJson:"{}",motionPreset:"", clipL:0,clipT:0,clipR:0,clipB:0,cropMode:"In", vector:"", points:"[]", closed:false, uid:"", parentUid:"", groupUid:"", label:"", locked:false, hidden:false, flow:"Column", mobileFlow:"Inherit", mobileGap:0, mobileHidden:false, gap:8, columns:3, semantic:"Auto", angle:0, skew:0, skewY:0, flipX:false, flipY:false, corner:0, sides:5, curve:50, fill:'Solid', secondary:'#20b7a0', direction:90, stroke:1, outline:'#000000', shadow:0, crop:0, fontSize:16, weight:400, leading:120, alignment:'Left', family:'sans-serif', motionX:0, motionY:0, motionAngle:0, motionScale:100, motionOpacity:100, duration:0 };
// Keep the established Tools API while delegating payload logic to the pure helper.
var twinKeys = Helpers.twinKeys;
function isRecord(value) { return Helpers.isRecord(value); }
function cloneRecord(value) { return Helpers.cloneRecord(value); }
function decodeTwinString(raw,field) { return Helpers.decodeTwinString(raw,field); }
function reconcileTwin(canonicalObj,twinStr,field) { return Helpers.reconcileTwin(canonicalObj,twinStr,field); }
function twin(node,key) { return Helpers.twin(node,key); }
function twins(node) { return Helpers.twins(node); }
function syncTwins(o) { return Helpers.syncTwins(o); }
function copy(o) {
    var n = {sx:o.sx, sy:o.sy, sw:o.sw, sh:o.sh, kind:o.kind, tint:o.tint, caption:o.caption, padding:o.padding};
    for (var key in defaults) n[key] = o[key] === undefined ? defaults[key] : o[key];
    // Explicitly keep canonical dictionary roles (and independent copies) as well as transport strings.
    for(const pair of twinKeys)n[pair[0]]=isRecord(o[pair[0]])?cloneRecord(o[pair[0]]):{};
    if(n.uiType==="nav-logo"&&n.family==="Georgia, serif")n.family="sans-serif";
    if(n.kind==="Path" && !n.vector)n.vector=JSON.stringify(Vector.read(n));
    n.notches=o.notches===undefined?"":o.notches;
    return n;
}
