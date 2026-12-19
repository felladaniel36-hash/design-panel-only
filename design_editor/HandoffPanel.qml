import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id:spec
    objectName:"handoffPanel"
    spacing:8
    property var draft:({})
    property var pages:[]
    function read(o){draft=Object.assign({},o);profile.currentIndex=Math.max(0,profile.indexOfValue(o.profile||""))}
    function write(key,value){const copy=Object.assign({},draft);copy[key]=value;draft=copy}
    function value(){return Object.assign({},draft,{profile:profile.currentValue||""})}
    // ids are saved in projects, so only the display names are grouped.
    readonly property var profiles:[{id:"",name:"General / annotation"},
        {id:"navigation",name:"Navigation › Bar or link"},{id:"breadcrumb",name:"Navigation › Breadcrumb label"},{id:"pagination",name:"Navigation › Pagination control"},
        {id:"form",name:"Form › Container"},{id:"field",name:"Form › Input"},{id:"submit",name:"Form › Submit control"},
        {id:"content",name:"Content › Text"},{id:"media",name:"Content › Image or placeholder"},{id:"grid",name:"Content › Breakpoint grid (frame)"},
        {id:"modal",name:"Overlay › Modal or drawer (frame)"},{id:"toast",name:"Overlay › Toast / banner settings"},
        {id:"accordion",name:"Layout › Accordion (frame)"},{id:"tabs",name:"Layout › Tabs (frame)"}]
    readonly property var common:[
        {key:"main",label:"Use as Skip to main content target",type:"bool",base:false},
        {key:"order",label:"Keyboard order (0 = normal document order)",type:"number",base:0,min:0,max:999},
        {key:"notes",label:"Developer notes",type:"text",base:"",hint:"API dependencies, edge cases or acceptance criteria"}]
    readonly property var rules:({
        navigation:[{key:"active",label:"Current link indicator (aria-current=page)",type:"bool",base:false},
            {key:"scroll",label:"Apply scrolled style after (px; 0 = off)",type:"number",base:0,min:0,max:4000},
            {key:"scrolled",label:"Scrolled style",type:"choice",base:"shadow",options:["shadow","compact","both"]}],
        breadcrumb:[{key:"truncate",label:"Long path treatment",type:"choice",base:"clamp",options:["clamp","middle","wrap"]},{key:"lines",label:"Maximum lines (0 = wrap)",type:"number",base:1,min:0,max:12}],
        pagination:[{key:"direction",label:"Control",type:"choice",base:"next",options:["first","previous","next","last"]},
            {key:"current",label:"Current page number",type:"number",base:1,min:1,max:9999},
            {key:"total",label:"Total page count",type:"number",base:1,min:1,max:9999}],
        field:[{key:"fieldType",label:"Input type",type:"choice",base:"text",options:["text","email","tel","url","number","textarea"]},
            {key:"placeholder",label:"Placeholder",type:"text",base:""},{key:"initial",label:"Initial input value",type:"text",base:""},
            {key:"fieldState",label:"Initial field state",type:"choice",base:"editable",options:["editable","read-only","disabled","error","success"]},
            {key:"required",label:"Required",type:"bool",base:false},{key:"mask",label:"Formatting mask",type:"choice",base:"none",options:["none","phone","currency"]},
            {key:"limit",label:"Character limit (0 = none)",type:"number",base:0,min:0,max:10000},
            {key:"counter",label:"Show character counter",type:"bool",base:false},
            {key:"error",label:"Inline validation message",type:"text",base:"Check this field."}],
        form:[{key:"validation",label:"Validate on",type:"choice",base:"submit",options:["submit","blur"]},
            {key:"submission",label:"Simulated submission outcome",type:"choice",base:"success",options:["success","redirect","failure"]},
            {key:"delay",label:"Simulated delay (ms)",type:"number",base:650,min:0,max:10000},
            {key:"message",label:"Success or failure message",type:"text",base:""},
            {key:"confirmation",label:"Confirmation page",type:"page",base:"",emptyLabel:"Choose page"}],
        content:[{key:"lines",label:"Maximum lines (0 = wrap)",type:"number",base:0,min:0,max:12},
            {key:"contentState",label:"Initial content state",type:"choice",base:"ready",options:["ready","empty","skeleton","spinner"]},
            {key:"message",label:"Empty-state message",type:"text",base:"No results found."},
            {key:"reset",label:"Show reset button in empty state",type:"bool",base:false}],
        media:[{key:"url",label:"Image URL (HTTP or HTTPS)",type:"text",base:""},
            {key:"alt",label:"Image alternative text",type:"text",base:""},{key:"ratio",label:"Aspect ratio",type:"choice",base:"16:9",options:["16:9","1:1","4:3","3:2","original box"]},
            {key:"fit",label:"Image fit",type:"choice",base:"cover",options:["cover","contain"]},
            {key:"message",label:"Image fallback text",type:"text",base:"Image unavailable"}],
        grid:[{key:"desktop",label:"Columns · desktop (≥ 1024px)",type:"number",base:4,min:1,max:12},
            {key:"tablet",label:"Columns · tablet (600–1023px)",type:"number",base:2,min:1,max:12},
            {key:"mobile",label:"Columns · mobile (< 600px)",type:"number",base:1,min:1,max:12},
            {key:"gap",label:"Grid gap (px)",type:"number",base:20,min:0,max:96},
            {key:"min",label:"Minimum card width (px; 0 = none)",type:"number",base:0,min:0,max:1440},
            {key:"max",label:"Maximum container width (px; 0 = authored)",type:"number",base:1280,min:0,max:1920}],
        modal:[{key:"dismissBackdrop",label:"Dismiss when the backdrop is clicked",type:"bool",base:true},
            {key:"dismissEscape",label:"Dismiss on Escape",type:"bool",base:true},
            {key:"lock",label:"Lock page scrolling while open",type:"bool",base:true},
            {key:"inside",label:"Scroll inside the overlay",type:"bool",base:true},
            {key:"dim",label:"Backdrop dimming (%)",type:"number",base:50,min:0,max:90}],
        toast:[{key:"message",label:"Toast or banner message",type:"text",base:"Done."},
            {key:"placement",label:"Position",type:"choice",base:"top-right",options:["top-right","bottom-center","top-center"]},
            {key:"duration",label:"Dismiss after (ms; 0 = manual)",type:"number",base:4000,min:0,max:60000},
            {key:"manual",label:"Manual close button",type:"bool",base:true},
            {key:"stack",label:"Allow multiple notices to stack",type:"bool",base:true}],
        accordion:[{key:"multiple",label:"Allow multiple sections to be open",type:"bool",base:false},{key:"first",label:"Open first section initially",type:"bool",base:true}],
        tabs:[{key:"fade",label:"Fade between panels",type:"bool",base:false}]
    })
    Label {text:"Handoff rules";font.bold:true}
    Label {text:"Choose a profile to add browser behaviour. Notes are included in the developer handoff report.";wrapMode:Text.WordWrap;Layout.fillWidth:true}
    ComboBox {id:profile;objectName:"handoffProfile";Layout.fillWidth:true;model:spec.profiles;textRole:"name";valueRole:"id"}
    FieldList {
        Layout.fillWidth:true
        prefix:"handoff-"
        fields:(spec.rules[profile.currentValue]||[]).concat(spec.common)
        draft:spec.draft
        pages:spec.pages
        onEdited:(key,value)=>spec.write(key,value)
    }
}
