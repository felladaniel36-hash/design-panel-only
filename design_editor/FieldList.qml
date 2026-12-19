pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Draws form rows from plain field descriptions, so a tab never hand-wires
// individual controls. Used by the Interactions and Handoff tabs.
//
// A field is: {key, label, type, base, min, max, options, hint, emptyLabel, showIf}
//   type  bool | number | decimal | text | choice | page | item
//   showIf  {key, in:[...]} or {key, notIn:[...]}  -> show the row only when that
//           field (in this list) has / does not have one of those values
// Values live in `draft` (a plain object keyed by field key); edits are reported
// through edited(key, value) and the owner decides how to store them.
ColumnLayout {
    id:list
    property var fields:[]
    property var draft:({})
    property var pages:[]          // [{id, name}] choices for type "page"
    property var items:[]          // [{id, name}] choices for type "item"
    property string prefix:"field-"
    signal edited(string key, var value)
    spacing:8

    function valueOf(key){
        const v=list.draft[key]
        if(v!==undefined)return v
        const f=list.fields.find(x=>x.key===key)
        return f?f.base:undefined
    }
    function visibleFor(f){
        const c=f.showIf
        if(!c)return true
        const v=String(list.valueOf(c.key)??"")
        if(c.in)return c.in.includes(v)
        if(c.notIn)return !c.notIn.includes(v)
        return true
    }
    // Every choice-like type becomes a [{id, name}] list for one ComboBox.
    function optionsFor(f){
        if(f.type==="page")return (f.emptyLabel?[{id:"",name:f.emptyLabel}]:[]).concat(list.pages)
        if(f.type==="item")return (f.emptyLabel?[{id:"",name:f.emptyLabel}]:[]).concat(list.items)
        return (f.options||[]).map(o=>typeof o==="string"?{id:o,name:o}:o)
    }

    Repeater {
        model:list.fields
        delegate:ColumnLayout {
            id:row
            required property var modelData
            readonly property var f:modelData
            readonly property var current:list.draft[f.key]??f.base??""
            readonly property var opts:list.optionsFor(f)
            visible:list.visibleFor(f)
            Layout.fillWidth:true
            spacing:2

            Label {visible:row.f.type!=="bool";text:row.f.label;Layout.fillWidth:true;wrapMode:Text.WordWrap}
            Loader {
                Layout.fillWidth:true
                sourceComponent:({bool:check,number:numeric,decimal:decimal,choice:choice,page:choice,item:choice})[row.f.type]||field
            }

            Component {id:check;CheckBox {objectName:list.prefix+row.f.key;text:row.f.label;checked:!!row.current;onToggled:list.edited(row.f.key,checked)}}
            Component {id:numeric;SpinBox {objectName:list.prefix+row.f.key;from:row.f.min;to:row.f.max;editable:true;value:Number(row.current);onValueModified:list.edited(row.f.key,value)}}
            // Decimals are kept as text while typing so "1." does not snap back to "1".
            Component {id:decimal;TextField {objectName:list.prefix+row.f.key;text:String(row.current);validator:DoubleValidator {bottom:row.f.min;top:row.f.max;locale:"C"} onTextEdited:list.edited(row.f.key,text)}}
            Component {id:choice;ComboBox {objectName:list.prefix+row.f.key;model:row.opts;textRole:"name";valueRole:"id";currentIndex:row.opts.findIndex(o=>o.id===row.current);onActivated:list.edited(row.f.key,currentValue)}}
            Component {id:field;TextField {objectName:list.prefix+row.f.key;text:String(row.current);placeholderText:row.f.hint||"";onTextEdited:list.edited(row.f.key,text)}}
        }
    }
}
