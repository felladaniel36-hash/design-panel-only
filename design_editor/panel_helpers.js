.pragma library

var twinKeys = [["event","eventJson"],["behaviour","behaviourJson"],["handoff","handoffJson"]];
function isRecord(value) { return value!==null && typeof value==="object" && !Array.isArray(value); }
function sequence(value) {
    if(Array.isArray(value))return true;
    if(!isRecord(value)||typeof value.length!=="number")return false;
    const keys=Object.keys(value);
    return keys.length===value.length&&keys.every((key,index)=>key===String(index));
}
function cloneRecord(value) {
    if(sequence(value)){
        const list=[];for(let i=0;i<value.length;i++)list.push(cloneRecord(value[i]));return list;
    }
    if(!isRecord(value))return value;
    const result={};for(const key of Object.keys(value))result[key]=cloneRecord(value[key]);return result;
}
function decodeTwinString(raw,field) {
    if(raw===undefined || raw===null || raw==="")return null;
    if(typeof raw!=="string") {
        if(isRecord(raw))return raw;
        throw new Error(field+" must be a JSON string or object");
    }
    if(!raw.trim())return null;
    let value;
    try { value=JSON.parse(raw); } catch(e) { throw new Error("Malformed "+field+": "+e.message); }
    if(!isRecord(value))throw new Error(field+" must decode to a JSON object");
    return value;
}
function reconcileTwin(canonicalObj,twinStr,field) {
    const canonical=isRecord(canonicalObj)?canonicalObj:{};
    const parsed=decodeTwinString(twinStr,field);
    return parsed===null?Object.assign({},canonical):Object.assign({},canonical,parsed);
}
function twin(node,key) {
    const pair=twinKeys.find(function(p){return p[0]===key;});
    if(!pair)return {};
    try { return reconcileTwin(node[key],node[pair[1]],pair[1]); }
    catch(e) { throw new Error("Node "+(node.uid||"?")+": "+e.message); }
}
function twins(node) {
    const out={};
    for(const pair of twinKeys)out[pair[0]]=twin(node,pair[0]);
    return out;
}
function syncTwins(o) {
    for(const pair of twinKeys) {
        const value=twin(o,pair[0]);
        o[pair[0]]=value;o[pair[1]]=JSON.stringify(value);
    }
    return o;
}

function collectAssets(topAssets,pages) {
        const out=[], seen=new Map(), aliases=new Map()
        function key(a){return a.id||a.name||""}
        function remember(a){
            const id=String(key(a));if(!id)return
            const entry=Object.assign({},a,{id:id})
            if(a.name&&!aliases.has(String(a.name)))aliases.set(String(a.name),id)
            if(a.provider&&a.name&&!aliases.has(String(a.provider)+":"+String(a.name)))aliases.set(String(a.provider)+":"+String(a.name),id)
            if(seen.has(id)){
                const old=out[seen.get(id)], merged=Object.assign({},entry,old)
                for(const k of Object.keys(entry))if((merged[k]===undefined||merged[k]===null||merged[k]==="")&&entry[k]!==undefined&&entry[k]!==null&&entry[k]!=="")merged[k]=entry[k]
                out[seen.get(id)]=merged
            }
            else{seen.set(id,out.length);out.push(entry)}
        }
        for(const a of (Array.isArray(topAssets)?topAssets:[]))if(isRecord(a))remember(a)
        for(const p of pages) for(const o of p.nodes){
            if(!o.assetName)continue
            const qualified=(o.assetProvider||"")+":"+o.assetName
            const id=(seen.has(qualified)?qualified:aliases.get(qualified))||aliases.get(String(o.assetName))||(seen.has(String(o.assetName))?String(o.assetName):qualified)
            const a={id:id,name:o.assetName,provider:o.assetProvider||""}
            if(o.assetSvg)a.svg=o.assetSvg
            if(seen.has(id)){
                const old=out[seen.get(id)], merged=Object.assign({},a,old)
                if(!merged.name&&a.name)merged.name=a.name
                if(!merged.provider&&a.provider)merged.provider=a.provider
                if(!merged.svg&&a.svg)merged.svg=a.svg
                out[seen.get(id)]=merged
            }else{seen.set(id,out.length);out.push(a);aliases.set(qualified,id);aliases.set(String(o.assetName),id)}
        }
        return out
}
