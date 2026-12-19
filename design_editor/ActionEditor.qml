import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Interaction tab, read top to bottom as a sentence:
//     WHEN  [trigger]   →   DO  [action] [its target and options]
//     (optional) only if a variable matches   ·   (optional) animation
//
// Everything it offers comes from action_schema.json; nothing is hard-coded here.
// Same contract as ElementBehaviour and HandoffPanel:  read(object)  /  value().
ColumnLayout {
    id:root
    objectName:"actionEditor"
    spacing:8

    // ---- given by the dialog ------------------------------------------------
    property var schema:({triggers:[],actions:[],fields:{},condition:{fields:[]},animation:{fields:[],directional:[]}})
    property var pages:[]               // [{id, name, nodes:[...]}] from allPages()
    property int activePage:0
    property string sourceUid:""        // the item being edited

    // ---- state: one flat object, the same shape that is saved ----------------
    property var draft:({})
    property bool useCondition:false

    function read(event){
        draft=Object.assign({trigger:"click"},event||{})
        useCondition=!!(event&&event.conditionKey)
    }
    function set(key,value){
        const copy=Object.assign({},draft);copy[key]=value
        if(key==="targetPageId"&&value!==draft.targetPageId)delete copy.targetId
        if(key==="targetType"&&value!==draft.targetType){delete copy.targetId;delete copy.targetPageId}
        if(key==="targetType"){
            const next=schema.actions.find(a=>a.id===value)
            if(next&&next.target==="item")copy.targetPageId=currentPageId
        }
        draft=copy
    }
    function setTrigger(id){
        const next=Object.assign({},draft,{trigger:id})
        const t=schema.triggers.find(x=>x.id===id)
        const a=schema.actions.find(x=>x.id===next.targetType)
        if(t&&t.momentary&&a&&!a.momentary)next.targetType=""   // hover/press only suit some actions
        draft=next
    }

    // ---- what is currently selected ------------------------------------------
    readonly property var trigger:schema.triggers.find(t=>t.id===draft.trigger)||schema.triggers[0]
    readonly property var action:schema.actions.find(a=>a.id===draft.targetType)||null
    readonly property string currentPageId:pages[activePage]?pages[activePage].id:""

    // Page and item choices for the target. The shown selection is always the saved one.
    readonly property string targetPageId:action&&action.target==="item"?currentPageId:(draft.targetPageId||currentPageId)
    readonly property var itemChoices:action&&(action.target==="item"||action.target==="pageItem")?candidates(targetPageId):[]
    readonly property string targetItemId:draft.targetId ? (itemChoices.some(o=>o.id===draft.targetId)?draft.targetId:"") : (itemChoices.length?itemChoices[0].id:"")
    readonly property var targetDraft:Object.assign({},draft,{targetPageId:targetPageId,targetId:targetItemId})

    function candidates(pageId){
        const page=pages.find(p=>p.id===pageId)
        const allowSelf=action&&(action.target==="pageItem"||action.allowSelf)
        // Real targets only: Groups and Design Sections have no exported anchor
        // (BehaviourController.targets keeps the same rule for the live pickers).
        return ((page&&page.nodes)||[])
            .filter(o=>o.uid&&!o.hidden&&!o.canvasHidden&&o.kind!=="Group"&&o.kind!=="Design Section"&&(allowSelf||o.uid!==sourceUid))
            .map(o=>({id:o.uid,name:(o.label||o.caption||o.kind)+" · "+o.uid}))
    }
    function field(key,overrides){return Object.assign({key:key},schema.fields[key],overrides||{})}
    function fieldsOf(keys){return (keys||[]).map(k=>field(k))}

    readonly property var triggerOptions:schema.triggers.map(t=>({id:t.id,name:t.name}))
    // While hovering / pressing can only run actions that undo themselves, so list only those.
    readonly property var actionOptions:[{id:"",name:"Do nothing"}].concat(
        schema.actions.filter(a=>!(trigger&&trigger.momentary)||a.momentary).map(a=>({id:a.id,name:a.group+" › "+a.name})))

    readonly property var targetFields:{
        if(!action||!action.target)return []
        const page=field("targetPageId")
        const item=field("targetId",{label:action.targetLabel||(action.target==="pageItem"?"Item to jump to":"Item")})
        return action.target==="page"?[page]:action.target==="pageItem"?[page,item]:[item]
    }
    readonly property var conditionFields:fieldsOf(schema.condition.fields)
    readonly property var animationFields:fieldsOf(schema.animation.fields)

    // Keys whose values are saved for the current choices (target keys are handled in value()).
    function dataKeys(){
        if(!action)return []
        let keys=(trigger.fields||[]).concat(action.fields||[])
        if(useCondition)keys=keys.concat(schema.condition.fields)
        if(action.transition)keys=keys.concat(schema.animation.fields)
        return keys.filter(key=>{
            const rule=schema.fields[key].showIf
            if(!rule)return true
            const value=String(draft[rule.key]??schema.fields[rule.key].base??"")
            return rule.in?rule.in.includes(value):rule.notIn?!rule.notIn.includes(value):true
        })
    }

    function value(){
        if(!action)return {}
        const out={trigger:trigger.id,targetType:action.id}
        if(action.target==="page"){out.targetPageId=targetPageId;out.targetId=targetPageId}   // page links store the page id twice (existing format)
        else if(action.target){out.targetPageId=targetPageId;out.targetId=targetItemId}
        for(const key of dataKeys()){
            const f=schema.fields[key]
            let v=draft[key]!==undefined?draft[key]:f.base
            if(f.type==="number")v=Number(v)
            else if(f.type==="decimal")v=Number(v)||0
            else if(f.required||f.format==="url")v=String(v).trim()
            out[key]=v
        }
        return out
    }

    // The first thing wrong, in plain words; empty when the action can be saved.
    readonly property string problem:{
        if(!action)return ""
        if(trigger?.momentary&&!action.momentary)return "Choose an action that can revert when hovering or pressing ends."
        if(action.target&&(!targetPageId||!pages.some(p=>p.id===targetPageId)))return "Choose an available page."
        if(action.target==="item"&&draft.targetPageId&&draft.targetPageId!==currentPageId)
            return "Item targets must be on the same page."
        if(action.target&&draft.targetId&&!targetItemId)
            return "The saved target is unavailable. Choose another item."
        if((action.target==="item"||action.target==="pageItem")&&!targetItemId)
            return action.target==="item"?(action.allowSelf?"This page has no items to target yet. Add one first."
                                                           :"This page has no other item to target yet. Add one first.")
                                          :"The chosen page has no items to jump to yet."
        if(draft.elsePageId&&!pages.some(p=>p.id===draft.elsePageId))return "The otherwise page no longer exists. Choose another page or clear it."
        for(const key of dataKeys()){
            const f=schema.fields[key], v=String(draft[key]!==undefined?draft[key]:(f.base??"")).trim()
            if(f.required&&!v)return f.label+" is required."
            if(f.format==="url"&&v&&!/^https?:\/\/.+/i.test(v))return f.label+" must start with http:// or https://"
            if(f.type==="decimal"&&isNaN(Number(v)))return f.label+" must be a number."
        }
        return ""
    }
    readonly property bool valid:problem===""

    // ---- the form -------------------------------------------------------------
    Label {text:"When";font.bold:true}
    ComboBox {
        objectName:"itemInteractionType";Layout.fillWidth:true
        model:root.triggerOptions;textRole:"name";valueRole:"id"
        currentIndex:Math.max(0,root.triggerOptions.findIndex(t=>t.id===root.trigger?.id))
        onActivated:root.setTrigger(currentValue)
    }
    FieldList {
        Layout.fillWidth:true;prefix:"action-"
        fields:root.fieldsOf(root.trigger?root.trigger.fields:[]);draft:root.draft
        visible:fields.length>0
        onEdited:(key,value)=>root.set(key,value)
    }

    Label {text:"Do this";font.bold:true}
    ComboBox {
        objectName:"itemTargetType";Layout.fillWidth:true
        model:root.actionOptions;textRole:"name";valueRole:"id"
        currentIndex:Math.max(0,root.actionOptions.findIndex(a=>a.id===(root.draft.targetType||"")))
        onActivated:root.set("targetType",currentValue)
    }
    Label {
        visible:!!(root.action&&root.action.hint);text:root.action&&root.action.hint?root.action.hint:""
        Layout.fillWidth:true;wrapMode:Text.WordWrap;opacity:.8
    }
    FieldList {
        Layout.fillWidth:true;prefix:"action-"
        fields:root.targetFields;draft:root.targetDraft
        pages:root.pages.map(p=>({id:p.id,name:p.name}));items:root.itemChoices
        visible:fields.length>0
        onEdited:(key,value)=>root.set(key,value)
    }
    FieldList {
        Layout.fillWidth:true;prefix:"action-"
        fields:root.fieldsOf(root.action?root.action.fields:[]);draft:root.draft
        visible:fields.length>0
        onEdited:(key,value)=>root.set(key,value)
    }

    CheckBox {
        visible:!!root.action;text:root.schema.condition.label
        checked:root.useCondition;onToggled:root.useCondition=checked
    }
    FieldList {
        Layout.fillWidth:true;prefix:"action-"
        visible:!!root.action&&root.useCondition
        fields:root.conditionFields;draft:root.draft
        pages:root.pages.map(p=>({id:p.id,name:p.name}))
        onEdited:(key,value)=>root.set(key,value)
    }

    FieldList {
        Layout.fillWidth:true;prefix:"action-"
        visible:!!root.action&&!!root.action.transition
        fields:root.animationFields;draft:root.draft
        onEdited:(key,value)=>root.set(key,value)
    }
}
