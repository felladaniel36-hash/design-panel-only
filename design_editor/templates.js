.pragma library

// Reference primitives: surface, ink, control border and 44px targets.
var catalog=[['Top Nav','nav','Centered-Logo Split Bar'],['Top Nav','pill','Floating / Pill Bar'],['Top Nav','double','Stacked Double-Row Bar'],['Top Nav','announcement','Announcement + Main Bar'],['Top Nav','trigger','Minimal Trigger-Only Bar'],['Top Nav','dropdown','Simple Dropdown Navbar'],['Top Nav','mega','Mega-Menu Navbar'],['Top Nav','overlay','Full-Screen Overlay Navbar'],['Top Nav','command','Search-Centric / Command Top Bar'],['Top Nav','workspace','App / Workspace Header'],['Top Nav','subnav','Sticky Tabs & Scroll Progress'],['Sidebar','sidebar','Sidebar'],['Sidebar','fixed-sidebar','Fixed Full-Width Sidebar'],['Sidebar','mini-rail','Collapsible / Mini Icon Rail'],['Sidebar','floating-sidebar','Floating / Detached Sidebar'],['Sidebar','hover-rail','Hover-to-Expand Rail'],['Sidebar','tree','Nested Accordion / Tree Sidebar'],['Sidebar','dual-rail','Dual-Rail (Split) Sidebar'],['Sidebar','drilldown','Drill-Down / Sliding Panel Sidebar'],['Sidebar','facets','Faceted Filter Sidebar'],['Sidebar','toc','Table-of-Contents / Anchor Rail'],['Sidebar','offcanvas','Off-Canvas Drawer Sidebar']];
// [key, tile name, label, height, width, radius, treatment, accessible name]
var buttonSpecs=[
 ['primary','Primary · 44 px','Save changes',44,144,8,'filled'],
 ['sharp','Square corners · 44 px','Continue',44,132,0,'filled'],
 ['soft','Soft rounded · 48 px','Get started',48,152,14,'filled'],
 ['pill','Pill · 48 px','Explore plans',48,152,9999,'filled'],
 ['outline','Outlined · 44 px','Learn more',44,132,8,'outline'],
 ['tonal','Tonal · 44 px','View details',44,136,8,'tonal'],
 ['ghost','Ghost · 44 px','Cancel',44,96,8,'ghost'],
 ['text','Text action · 40 px','Show details',40,120,4,'text'],
 ['elevated','Elevated · 48 px','Open workspace',48,168,12,'elevated'],
 ['danger','Destructive · 44 px','Delete project',44,144,8,'danger'],
 ['micro','Dense icon · 24 px','⋯',24,24,4,'outline','More actions'],
 ['xs','Extra small · 32 px','Edit',32,72,6,'filled'],
 ['sm','Small · 36 px','Apply',36,88,6,'filled'],
 ['field','Field height · 40 px','Search',40,104,8,'filled'],
 ['comfort','Comfortable · 48 px','Continue',48,132,8,'filled'],
 ['large','Large · 56 px','Start a project',56,180,12,'filled'],
 ['hero','Hero CTA · 64 px','Get started',64,196,16,'filled'],
 ['xl','Expressive · 96 px','Start',96,212,9999,'filled'],
 ['xxl','Expressive · 136 px','Start',136,256,28,'filled'],
 ['icon-square','Square icon · 44 px','+',44,44,0,'filled','Add item'],
 ['icon-round','Round icon · 44 px','⌕',44,44,9999,'tonal','Search'],
 ['fab','Floating action · 56 px','+',56,56,16,'elevated','Create item'],
 ['icon-label','Icon + label · 48 px','＋  New project',48,164,8,'filled'],
 ['full','Full-width · 48 px','Continue',48,0,8,'filled'],
 ['toggle','Toggle · 44 px','Favorite',44,120,9999,'toggle'],
 ['disabled','Disabled · 44 px','Unavailable',44,144,8,'disabled'],
 ['busy','Loading · 44 px','Saving…',44,132,8,'busy']
];
buttonSpecs.forEach(function(s){catalog.push(['Buttons','button-'+s[0],s[1]]);});
function buttonRecipe(id,available){
    var s=buttonSpecs.find(function(b){return 'button-'+b[0]===id});
    if(!s)return {nodes:[],height:0};
    var h=s[3],w=Math.min(available,s[4]||available), variant=s[6];
    var fills={filled:'#1d4ed8',outline:'',tonal:'#dbeafe',ghost:'',text:'',elevated:'#ffffff',danger:'#b91c1c',toggle:'#eff6ff',disabled:'#e2e8f0',busy:'#1d4ed8'};
    var inks={filled:'#ffffff',outline:'#1d4ed8',tonal:'#1e3a8a',ghost:'#334155',text:'#1d4ed8',elevated:'#0f172a',danger:'#ffffff',toggle:'#1e40af',disabled:'#475569',busy:'#ffffff'};
    return {height:h,nodes:[{x:0,y:0,w:w,h:h,parent:-1,kind:'Text',caption:s[2],semantic:'button',uiType:'kit-'+variant,uiLabel:s[7]||'',uiFill:fills[variant],tint:inks[variant],stroke:variant==='outline'?1:0,outline:'#64748b',corner:s[5],padding:0,alignment:'Center',fontSize:s[7]?(h<=24?16:22):h>=96?24:h>=56?17:h<=36?13:14,weight:600}]};
}
[['wire-start','Website starter · grayscale'],['wire-nav','Header · logo, links & CTA'],['wire-hero','Hero · headline & media'],['wire-features','Feature cards · responsive grid'],['wire-form','Conversion · contact form'],['wire-footer','Footer · links & contact']].forEach(function(t){catalog.push(['Wireframe',t[0],t[1]])});
function wireRecipe(id,w){
    var nodes=[],height=0, compact=w<620, pad=compact?16:36;
    function frame(x,y,width,h,parent,semantic,fill,handoff){
        var i=nodes.length;nodes.push({kind:'Frame',x:x,y:y,w:width,h:h,parent:parent,semantic:semantic,caption:'',
            tint:fill||'#ffffff',fill:fill?'Solid':'None',stroke:0,padding:0,handoff:handoff||{}});return i;
    }
    function text(c,x,y,width,h,parent,semantic,size,weight,handoff){
        nodes.push({kind:'Text',x:x,y:y,w:width,h:h,parent:parent,semantic:semantic,caption:c,padding:0,stroke:0,tint:'#20262d',
            fontSize:size,weight:weight||400,handoff:handoff||{},paragraphText:true});
    }
    if(id==='wire-start'){
        ['wire-nav','wire-hero','wire-features','wire-form','wire-footer'].forEach(function(part){
            var section=wireRecipe(part,w), offset=nodes.length;
            section.nodes.forEach(function(n){var o=Object.assign({},n);o.parent=n.parent<0?-1:n.parent+offset;o.y+=height;nodes.push(o)});
            height+=section.height+20;
        });
        return {nodes:nodes,height:height};
    }
    if(id==='wire-nav'){
        height=72;frame(0,0,w,height,-1,'nav','#eeeeee',{profile:'navigation',scroll:50,scrolled:'shadow',notes:'Choose sticky or fixed in Element behaviour. Connect menu and CTA destinations in Interactions.'});
        text('Logo',pad,20,96,38,0,'a',24,700);
        if(compact)text('☰ Menu',w-pad-87,22,87,32,0,'button',17,600,{notes:'Pair with Open overlay → a drawer frame with the Modal profile.'});
        else{['Features','About','Contact'].forEach(function(c,i){text(c,160+i*104,23,96,34,0,'a',16,500)});text('Get started',w-pad-120,23,120,34,0,'button',16,700);}
    }
    if(id==='wire-hero'){
        height=compact?455:330;frame(0,0,w,height,-1,'section','#f3f3f3',{main:true,notes:'Hero headline should remain the page’s H1.'});
        var copy=compact?w-2*pad:w*.44, mediaX=compact?pad:w*.52, mediaY=compact?206:46, mediaW=w-mediaX-pad;
        text('A clear headline goes here',pad,37,copy,85,0,'h1',compact?32:46,700);
        text('A short description explains the benefit and what to do next.',pad,126,copy,42,0,'p',17,400);
        text('Primary action',pad,172,150,30,0,'button',16,700);
        frame(mediaX,mediaY,mediaW,Math.min(220,height-mediaY-12),0,'div','#d8d8d8',{profile:'media',ratio:'original box',message:'Product or hero image',alt:'Product preview'});
    }
    if(id==='wire-features'){
        var count=compact?1:3, gap=18, cw=(w-2*pad-(count-1)*gap)/count;
        height=compact?430:174;frame(0,0,w,height,-1,'section','',{profile:'grid',desktop:3,tablet:2,mobile:1,gap:18,min:180,max:1280,notes:'Cards reflow in the exported browser; adjust frame height as needed.'});
        for(var i=0;i<3;i++){
            var x=pad+(i%count)*(cw+gap),y=10+Math.floor(i/count)*136;
            var card=frame(x,y,cw,120,0,'article','#eaeaea');
            text('Feature '+(i+1),x+14,y+16,cw-28,31,card,'h2',21,650);
            text('Describe a benefit in one or two lines.',x+14,y+54,cw-28,46,card,'p',15,400,{profile:'content',lines:2});
        }
    }
    if(id==='wire-form'){
        height=333;frame(0,0,w,height,-1,'form','#f0f0f0',{profile:'form',validation:'blur',submission:'success',delay:650});
        var fw=Math.min(w-2*pad,480);
        text('Contact us',pad,20,fw,40,0,'h2',29,700);
        text('Your name',pad,74,fw,54,0,'span',16,500,{profile:'field',required:true,placeholder:'Full name',error:'Enter your name.'});
        text('Email',pad,148,fw,54,0,'span',16,500,{profile:'field',fieldType:'email',required:true,placeholder:'you@example.com',error:'Enter a valid email address.'});
        text('Send message',pad,232,160,45,0,'button',16,700,{profile:'submit'});
    }
    if(id==='wire-footer'){
        height=125;frame(0,0,w,height,-1,'footer','#e4e4e4');
        text('Company',pad,20,130,32,0,'span',20,700);
        text('Contact · Privacy · Social',pad,57,w-2*pad,30,0,'p',15,400);
        text('© Company',pad,91,150,28,0,'span',13,400);
    }
    return {nodes:nodes,height:height};
}
function materialize(id,width,mobile) {
    if(id.indexOf('wire-')===0)return wireRecipe(id,width);
    if(id.indexOf('button-')===0)return buttonRecipe(id,width);
    if(id==='offcanvas')return offCanvas(width);
    if(id==='toc')return tocRail(width);
    if(id==='facets')return facets(width);
    if(id==='drilldown')return drilldown(width);
    if(id==='dual-rail')return dualRail(width);
    if(id==='tree')return treeSidebar(width);
    if(id==='hover-rail')return hoverRail(width);
    if(id==='floating-sidebar')return floatingSidebar(width);
    if(id==='mini-rail')return miniRail(width);
    if(id==='fixed-sidebar')return fixedSidebar(width);
    if(id==='sidebar')return sidebar(width);
    if(id==='subnav')return stickyTabs(width);
    if(id==='workspace')return workspaceBar(width);
    if(id==='command')return commandBar(width);
    if(id==='overlay')return overlayBar(width);
    if(id==='mega')return megaBar(width);
    if(id==='dropdown')return dropdownBar(width);
    if(id==='trigger')return triggerBar(width);
    if(id==='announcement')return announcement(width);
    if(id==='double')return doubleRow(width);
    if(id==='pill')return pill(width);
    if(id!=='nav')return {nodes:[],height:0};
    var compact=mobile||width<640, height=compact?120:72;
    var nodes=[{x:0,y:0,w:width,h:height,parent:-1,kind:'Frame',caption:'',semantic:'nav',uiLabel:'Primary navigation',uiType:'split-navbar',tint:'#ffffff',fill:'Solid',outline:'#e2e8f0',stroke:1,padding:0,flow:'Row',mobileFlow:'Column'}];
    function item(caption,role,x,y,w){
        var logo=role==='nav-logo', cta=role==='nav-action';
        nodes.push({x:x,y:y,w:w,h:44,parent:0,kind:'Text',caption:caption,semantic:'a',uiType:role,tint:cta?'#ffffff':'#0f172a',uiFill:cta?'#0f172a':'',stroke:0,corner:cta?8:0,padding:0,alignment:logo||cta?'Center':'Left',fontSize:logo?24:14,weight:logo?700:cta?600:400,family:'sans-serif'});
    }
    var center=(width-132)/2;
    item('ATELIER', 'nav-logo',center,compact?8:14,132);
    var left=compact?16:32, y=compact?64:14;
    item('Collection','nav-left',left,y,76);
    item('Journal','nav-left',compact?left+80:left+100,y,48);
    var right=width-(compact?16:32);
    item('About','nav-right',right-(compact?134:150),y,42);
    item('Contact','nav-action',right-84,y,84);
    return {nodes:nodes,height:height};
}

function pill(width){
    var narrow=width<480, h=64;
    var root={x:0,y:0,w:width,h:h,parent:-1,kind:'Frame',caption:'',semantic:'nav',uiLabel:'Primary navigation',uiType:'floating-pill-nav',tint:'#ffffff',fill:'Solid',outline:'#e2e8f0',stroke:1,corner:32,shadow:10,padding:0,flow:'Row'};
    var nodes=[root];
    function item(c,role,x,w,active){
        nodes.push({x:x,y:10,w:w,h:44,parent:0,kind:'Text',caption:c,semantic:'a',uiType:role,tint:role==='pill-action'?'#ffffff':'#0f172a',uiFill:role==='pill-action'?'#0f172a':active?'#f1f5f9':'',corner:9999,alignment:'Center',padding:0,stroke:0,fontSize:14,weight:role==='pill-link'?500:700});
    }
    item('Orbit','pill-brand',14,52,false);
    var start=narrow?68:Math.max(82,(width-262)/2);
    item('Home','pill-link',start,54,true);
    item('Work','pill-link',start+56,52,false);
    if(!narrow)item('About','pill-link',start+112,58,false);
    item('Contact','pill-action',width-94,80,false);
    return {nodes:nodes,height:h};
}

function doubleRow(w){
    var narrow=w<640, top=narrow?104:60, pad=narrow?12:32;
    var nodes=[];
    function frame(x,y,width,h,parent,tag,type,color){
        nodes.push({x:x,y:y,w:width,h:h,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:tag==='nav'?'Product categories':'',tint:color,fill:'Solid',outline:'#e5e7eb',stroke:type==='double-navbar'?1:0,padding:0,flow:'Row',mobileFlow:'Row'});
    }
    function text(c,x,y,width,parent,tag,type,label){
        nodes.push({x:x,y:y,w:width,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:label||'',tint:'#0f172a',stroke:0,padding:0,fontSize:type==='double-brand'?21:14,weight:type==='double-brand'?700:500});
    }
    frame(0,0,w,top+44,-1,'header','double-navbar','#ffffff');
    frame(0,0,w,top,0,'div','double-top','#ffffff');
    text('Market',pad,narrow?0:8,82,1,'a','double-brand');
    var searchWidth=narrow?w-pad*2:Math.min(480,w-360);
    text('Search products…',narrow?pad:(w-searchWidth)/2,narrow?48:8,searchWidth,1,'input','search','Search products');
    text('Log in',w-pad-118,narrow?0:8,50,1,'a','double-link');
    text('Cart (2)',w-pad-58,narrow?0:8,58,1,'a','double-link');
    frame(0,top,w,44,0,'nav','double-bottom','#f9fafb');
    var labels=['Electronics','Fashion','Home & Garden','Deals','Support'];
    var widths=narrow?[74,52,103,36,52]:[84,62,115,42,65], x=pad;
    for(var i=0;i<labels.length;i++){
        if(x+widths[i]>w-pad){text(labels[i],Math.max(pad,w-pad-widths[i]),top,widths[i],6,'a','double-overflow');nodes[nodes.length-1].canvasHidden=true;x+=widths[i]+4;continue;}
        text(labels[i],x,top,widths[i],6,'a','double-link');x+=widths[i]+(narrow?4:28);
    }
    return {nodes:nodes,height:top+44};
}

function announcement(w){
    var compact=w<640, strip=compact?48:36, h=strip+68, nodes=[];
    function frame(y,height,parent,tag,type,fill){
        nodes.push({x:0,y:y,w:w,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:tag==='nav'?'Primary navigation':'',tint:fill,fill:'Solid',outline:'#e5e7eb',stroke:parent<0?1:0,padding:0,flow:'Row',mobileFlow:'Row'});
    }
    function label(c,x,y,width,height,parent,tag,type,ink,size,weight){
        nodes.push({x:x,y:y,w:width,h:height,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:type==='promo-dismiss'?'Dismiss announcement':'',tint:ink||'#0f172a',stroke:0,padding:0,fontSize:size||14,weight:weight||500});
    }
    frame(0,h,-1,'header','promo-header','#ffffff');
    frame(0,strip,0,'div','promo-strip','#111827');
    var start=compact?12:(w-296)/2;
    label('Free shipping on orders over $50',start,0,216,strip,1,'span','promo-copy','#ffffff',13);
    label('Shop now',compact?Math.min(226,w-124):start+224,0,72,strip,1,'a','promo-link','#93c5fd',13,600);
    label('×',w-42,0,36,strip,1,'button','promo-dismiss','#ffffff',22);
    frame(strip,68,0,'nav','promo-main','#ffffff');
    var y=strip+12, pad=compact?12:32, x=compact?86:(w-260)/2;
    label('FIELD',pad,y,65,44,5,'a','promo-brand',null,20,700);
    label('Shop',x,y,36,44,5,'a','promo-nav');
    label('Collections',x+(compact?41:72),y,76,44,5,'a','promo-nav');
    label('About',x+(compact?119:180),y,42,44,5,'a','promo-nav');
    label('Cart (0)',w-pad-53,y,53,44,5,'a','promo-cart',null,14,600);
    return {nodes:nodes,height:h};
}

function triggerBar(w){
    var pad=w<640?16:40;
    return {height:80,nodes:[
        {x:0,y:0,w:w,h:80,parent:-1,kind:'Frame',caption:'',semantic:'header',uiType:'trigger-bar',tint:'#ffffff',fill:'None',stroke:0,padding:0,flow:'Row',mobileFlow:'Row'},
        {x:pad,y:18,w:106,h:44,parent:0,kind:'Text',caption:'STUDIO',semantic:'a',uiType:'trigger-brand',tint:'#0f172a',stroke:0,padding:0,fontSize:22,weight:700},
        {x:w-pad-112,y:18,w:112,h:44,parent:0,kind:'Text',caption:'Menu',semantic:'button',uiType:'trigger-button',uiLabel:'Open menu',tint:'#0f172a',stroke:0,padding:0,fontSize:14,weight:600,alignment:'Right'}
    ]};
}

function dropdownBar(w){
    var narrow=w<640, pad=narrow?12:32, end=w-pad, start=end-(narrow?245:370), summaryX=start+(narrow?49:69);
    var panelW=216, panelX=Math.min(summaryX,end-panelW), top=76;
    var nodes=[{x:0,y:0,w:w,h:68,parent:-1,kind:'Frame',caption:'',semantic:'nav',uiLabel:'Primary navigation',uiType:'dropdown-navbar',tint:'#ffffff',fill:'Solid',outline:'#e5e7eb',stroke:1,padding:0,flow:'Row',mobileFlow:'Row'}];
    function label(c,x,y,width,parent,tag,type){
        nodes.push({x:x,y:y,w:width,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:'#111827',stroke:0,padding:0,fontSize:type==='dropdown-brand'?20:narrow?13:15,weight:type==='dropdown-brand'?700:500});
    }
    label('Forma',pad,12,65,0,'a','dropdown-brand');
    label('Home',start,12,44,0,'a','dropdown-link');
    label('Services',summaryX,12,88,0,'summary','dropdown-trigger');
    label('Pricing',end-(narrow?101:148),12,48,0,'a','dropdown-link');
    label('Contact',end-53,12,53,0,'a','dropdown-link');
    nodes.push({x:panelX,y:top,w:panelW,h:148,parent:0,kind:'Frame',caption:'',semantic:'ul',uiType:'dropdown-panel',tint:'#ffffff',fill:'Solid',outline:'#e5e7eb',stroke:1,corner:8,shadow:8,padding:8,flow:'Column',mobileFlow:'Column'});
    ['Web Design','UI/UX Audits','Development'].forEach(function(c,i){label(c,panelX+16,top+8+i*44,panelW-32,5,'a','dropdown-item');});
    return {nodes:nodes,height:top+148};
}

function megaBar(w){
    var compact=w<640, pad=compact?16:32, gap=compact?12:24, start=76;
    var inner=w-2*pad, col=compact?inner:(inner-2*gap)/3;
    var panelH=compact?560:228, nodes=[];
    function frame(x,y,width,h,parent,tag,type,fill,corner){
        var i=nodes.length;
        nodes.push({x:x,y:y,w:width,h:h,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:tag==='nav'?'Primary navigation':'',tint:fill,fill:fill?'Solid':'None',outline:'#e5e7eb',stroke:type==='mega-navbar'||type==='mega-panel'?1:0,corner:corner||0,shadow:type==='mega-panel'?10:0,padding:0,flow:'Row',mobileFlow:'Column'});
        if(!fill)nodes[i].tint='#ffffff';
        return i;
    }
    function label(c,x,y,width,h,parent,tag,type,size,ink){
        nodes.push({x:x,y:y,w:width,h:h,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:ink||'#0f172a',stroke:0,padding:0,fontSize:size||15,weight:type==='mega-brand'||type==='mega-heading'?700:500});
    }
    frame(0,0,w,70,-1,'nav','mega-navbar','#ffffff');
    label('Signal',pad,13,74,44,0,'a','mega-brand',22);
    label('Products',w-pad-(compact?192:258),13,88,44,0,'summary','mega-trigger');
    label('Pricing',w-pad-(compact?90:126),13,54,44,0,'a','mega-link');
    label('Docs',w-pad-36,13,36,44,0,'a','mega-link');
    var panel=frame(0,start,w,panelH,0,'div','mega-panel','#ffffff',8);
    var groups=[['Analytics','Real-Time Tracking','User Funnels','Custom Reports'],['Automation','Email Workflows','Lead Scoring','Webhooks']];
    groups.forEach(function(g,i){
        var x=pad+(compact?0:i*(col+gap)), y=start+20+(compact?i*178:0);
        var parent=frame(x,y,col,166,panel,'div','mega-col','');
        label(g[0],x,y,col,32,parent,'h2','mega-heading',17);
        for(var j=1;j<g.length;j++)label(g[j],x,y+32+(j-1)*44,col,44,parent,'a','mega-item',14,'#374151');
    });
    var x=pad+(compact?0:2*(col+gap)),y=start+20+(compact?356:0);
    var card=frame(x,y,col,176,panel,'div','mega-featured','#eff6ff',12);
    label('NEW RELEASE',x+16,y+12,col-32,24,card,'span','mega-eyebrow',12,'#1d4ed8');
    label('AI Dashboard Builder',x+16,y+38,col-32,40,card,'h2','mega-heading',19);
    label('Build and share dashboards from your data.',x+16,y+78,col-32,48,card,'p','mega-description',14,'#475569');
    label('Learn more →',x+16,y+126,col-32,44,card,'a','mega-item',14,'#1d4ed8');
    return {nodes:nodes,height:start+panelH};
}

function overlayBar(w){
    var compact=w<640, pad=compact?20:40, y=76, h=compact?560:490;
    var nodes=[];
    function frame(x,y,width,h,parent,tag,type,fill,label){
        var i=nodes.length;
        nodes.push({x:x,y:y,w:width,h:h,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:label||'',tint:fill||'#ffffff',fill:fill?'Solid':'None',stroke:0,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function text(c,x,y,width,h,parent,tag,type,size,color,weight){
        nodes.push({x:x,y:y,w:width,h:h,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:color,stroke:0,padding:0,fontSize:size,weight:weight||500});
    }
    frame(0,0,w,y,-1,'header','editorial-top',null);
    text('STUDIO',pad,16,108,44,0,'a','editorial-brand',22,'#0f172a',700);
    text('Menu',w-pad-68,16,68,44,0,'button','editorial-trigger',15,'#0f172a',600);
    var dialog=frame(0,y,w,h,0,'dialog','editorial-overlay','#111827','Studio navigation');
    text('Close ×',w-pad-72,y+12,72,44,dialog,'button','editorial-close',15,'#ffffff',600);
    var grid=frame(pad,y+62,w-pad*2,h-76,dialog,'div','editorial-grid',null);
    var links=frame(pad,y+62,compact?w-pad*2:(w-pad*2)*.64,compact?315:352,grid,'nav','editorial-links',null,'Primary links');
    ['Work','Services','About','Journal','Contact'].forEach(function(c,i){
        text(c,pad,y+62+i*(compact?59:68),nodes[links].w,compact?59:68,links,'a','editorial-destination',compact?42:56,'#ffffff',600);
    });
    var mx=compact?pad:pad+nodes[links].w+24, my=compact?y+386:y+106;
    var meta=frame(mx,my,w-mx-pad,136,grid,'div','editorial-meta',null);
    text('NEW BUSINESS',mx,my,nodes[meta].w,28,meta,'span','editorial-kicker',13,'#93c5fd',700);
    text('hello@studio.com',mx,my+30,nodes[meta].w,44,meta,'a','editorial-email',18,'#ffffff');
    text('Instagram ↗',mx,my+78,nodes[meta].w,44,meta,'a','editorial-social',15,'#cbd5e1');
    return {nodes:nodes,height:y+h};
}

function commandBar(w){
    var compact=w<640, pad=compact?12:24, h=compact?108:60, sw=compact?w-24:Math.min(480,w-320), sx=(w-sw)/2;
    var nodes=[{x:0,y:0,w:w,h:h,parent:-1,kind:'Frame',caption:'',semantic:'header',uiType:'command-navbar',tint:'#ffffff',fill:'Solid',outline:'#e5e7eb',stroke:1,padding:0,flow:'Row',mobileFlow:'Column'}];
    function label(c,x,y,width,tag,type,fill,ink,weight){
        nodes.push({x:x,y:y,w:width,h:44,parent:0,kind:'Text',caption:c,semantic:tag,uiType:type,uiFill:fill||'',tint:ink||'#0f172a',stroke:0,padding:0,corner:8,fontSize:14,weight:weight||500,alignment:type==='command-avatar'||type==='command-bell'?'Center':'Left'});
    }
    label('Workspace',pad,8,100,'a','command-brand','','#0f172a',700);
    label('Search docs, projects, or commands…',sx,compact?54:8,sw,'button','command-trigger','#f1f5f9','#475569');
    label('♢',w-pad-90,8,44,'span','command-bell','','#475569');
    label('JD',w-pad-40,8,40,'span','command-avatar','#dbeafe','#1d4ed8',700);
    return {nodes:nodes,height:h};
}

function workspaceBar(w){
    var compact=w<640, pad=compact?8:20, x=pad+52;
    var nodes=[{x:0,y:0,w:w,h:52,parent:-1,kind:'Frame',caption:'',semantic:'header',uiType:'workspace-topbar',tint:'#ffffff',fill:'Solid',outline:'#e5e7eb',stroke:1,padding:0,flow:'Row',mobileFlow:'Row'}];
    function label(c,pos,width,parent,tag,type,ink,fill){
        nodes.push({x:pos,y:4,w:width,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:ink||'#0f172a',uiFill:fill||'',stroke:0,padding:0,fontSize:compact?12:14,weight:type==='crumb-current'?600:500,alignment:type==='workspace-toggle'||type==='workspace-avatar'||type==='workspace-share'?'Center':'Left'});
    }
    label('☰',pad,44,0,'button','workspace-toggle');
    nodes.push({x:x,y:0,w:w-x-pad-106,h:52,parent:0,kind:'Frame',caption:'',semantic:'nav',uiType:'workspace-crumbs',uiLabel:'Breadcrumb',tint:'#ffffff',fill:'None',stroke:0,padding:0,flow:'Row',mobileFlow:'Row'});
    label('Acme Corp',x,compact?65:79,2,'a','crumb-root','#475569');
    label('Design System',x+(compact?68:94),compact?24:112,2,'a','crumb-folder','#475569');
    label('Navigation',x+(compact?94:222),compact?68:92,2,'span','crumb-current');
    label('Share',w-pad-100,60,0,'button','workspace-share','#0f172a','#f1f5f9');
    label('JD',w-pad-34,34,0,'span','workspace-avatar','#1d4ed8','#dbeafe');
    return {nodes:nodes,height:52};
}

function stickyTabs(w){
    var compact=w<640, pad=compact?12:24, widths=compact?[82,78,57,70]:[100,94,69,88];
    var nodes=[{x:0,y:0,w:w,h:51,parent:-1,kind:'Frame',caption:'',semantic:'nav',uiType:'sticky-subnav',uiLabel:'On this page',tint:'#ffffff',fill:'Solid',outline:'#e5e7eb',stroke:1,padding:0,flow:'Row',mobileFlow:'Row'}];
    var x=pad;
    ['Overview','Features','Specs','Pricing'].forEach(function(c,i){
        nodes.push({x:x,y:0,w:widths[i],h:48,parent:0,kind:'Text',caption:c,semantic:'a',uiType:'sticky-tab',tint:i===0?'#1d4ed8':'#475569',stroke:0,padding:0,fontSize:14,weight:i===0?700:500});
        x+=widths[i];
    });
    nodes.push({x:0,y:48,w:w,h:3,parent:0,kind:'Rectangle',caption:'',semantic:'Auto',uiType:'sticky-track',tint:'#e2e8f0',fill:'Solid',stroke:0,padding:0});
    nodes.push({x:0,y:48,w:w*.24,h:3,parent:0,kind:'Rectangle',caption:'',semantic:'Auto',uiType:'sticky-progress',tint:'#2563eb',fill:'Solid',stroke:0,padding:0});
    return {nodes:nodes,height:51};
}

function sidebar(w){
    var h=448, pad=16, inner=w-2*pad;
    var nodes=[{x:0,y:0,w:w,h:h,parent:-1,kind:'Frame',caption:'',semantic:'aside',uiType:'sidebar-template',uiLabel:'Workspace sidebar',tint:'#f8fafc',fill:'Solid',outline:'#e2e8f0',stroke:1,corner:12,padding:16,flow:'Column',mobileFlow:'Column'}];
    function label(c,y,parent,tag,type,color,fill){
        nodes.push({x:pad,y:y,w:inner,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:color,uiFill:fill||'',stroke:0,padding:0,corner:8,fontSize:type==='sidebar-brand'?20:type==='sidebar-group'?12:15,weight:type==='sidebar-brand'||type==='sidebar-group'||type==='sidebar-current'?700:500});
    }
    label('Workspace',16,0,'span','sidebar-brand','#0f172a');
    nodes.push({x:pad,y:68,w:inner,h:364,parent:0,kind:'Frame',caption:'',semantic:'nav',uiType:'sidebar-links',uiLabel:'Workspace navigation',tint:'#f8fafc',fill:'None',stroke:0,padding:0,flow:'Column',mobileFlow:'Column'});
    label('WORKSPACE',68,2,'h2','sidebar-group','#475569');
    label('Overview',108,2,'a','sidebar-current','#1d4ed8','#dbeafe');
    label('Projects',156,2,'a','sidebar-link','#334155');
    label('Reports',204,2,'a','sidebar-link','#334155');
    label('PREFERENCES',256,2,'h2','sidebar-group','#475569');
    label('Settings',296,2,'a','sidebar-link','#334155');
    label('Help center',344,2,'a','sidebar-link','#334155');
    return {nodes:nodes,height:h};
}

function fixedSidebar(w){
    var nodes=[], pad=16, inner=w-pad*2, h=680;
    function frame(x,y,width,height,parent,tag,type,fill,label){
        var i=nodes.length;
        nodes.push({x:x,y:y,w:width,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:label||'',tint:fill||'#ffffff',fill:fill?'Solid':'None',outline:'#e2e8f0',stroke:parent<0?1:0,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function label(c,y,parent,tag,type,icon,ink,fill){
        nodes.push({x:pad,y:y,w:inner,h:type==='dock-group'?30:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:icon||'',tint:ink||'#334155',uiFill:fill||'',stroke:0,padding:0,corner:8,fontSize:type==='dock-brand'?16:type==='dock-group'?11:14,weight:type==='dock-brand'||type==='dock-group'||type==='dock-active'?700:500});
    }
    frame(0,0,w,h,-1,'aside','dock-sidebar','#ffffff','Acme workspace sidebar');
    label('Acme Workspace',16,0,'span','dock-brand','◈','#0f172a');
    var nav=frame(pad,72,inner,418,0,'nav','dock-nav','','Workspace navigation');
    label('MAIN',76,nav,'h2','dock-group','','#64748b');
    label('Dashboard',108,nav,'a','dock-active','▦','#1d4ed8','#dbeafe');
    label('Customers',154,nav,'a','dock-link','♙');
    label('Products',200,nav,'a','dock-link','◇');
    label('ANALYTICS',248,nav,'h2','dock-group','','#64748b');
    label('Reports',280,nav,'a','dock-link','▥');
    label('Activity',326,nav,'a','dock-link','↗');
    label('TEAM',374,nav,'h2','dock-group','','#64748b');
    label('Members',406,nav,'a','dock-link','◎');
    label('Billing',452,nav,'a','dock-link','▤');
    var footer=frame(pad,520,inner,144,0,'div','dock-footer','');
    label('Settings',524,footer,'a','dock-link','⚙');
    label('Help center',568,footer,'a','dock-link','ⓘ');
    label('Jordan Davis',618,footer,'span','dock-user','JD','#0f172a','#f1f5f9');
    return {nodes:nodes,height:h};
}

function miniRail(w){
    var nodes=[], h=360;
    function frame(x,y,width,height,parent,tag,type,fill,label){
        var i=nodes.length;
        nodes.push({x:x,y:y,w:width,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:label||'',tint:'#ffffff',fill:fill?'Solid':'None',outline:'#e2e8f0',stroke:parent<0?1:0,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function label(c,x,y,width,parent,tag,type,icon){
        nodes.push({x:x,y:y,w:width,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:icon||'',tint:type==='mini-active'?'#1d4ed8':'#334155',uiFill:type==='mini-active'?'#dbeafe':type==='mini-toggle'?'#f1f5f9':'',stroke:0,padding:0,corner:8,alignment:type==='mini-toggle'?'Center':'Left',fontSize:type==='mini-brand'?18:14,weight:type==='mini-brand'||type==='mini-active'?700:500});
    }
    frame(0,0,w,h,-1,'aside','mini-sidebar',true,'Acme sidebar');
    var header=frame(12,12,w-24,50,0,'div','mini-header',false);
    label('Acme',12,12,w-86,header,'span','mini-brand','◈');
    label('⇄',w-56,12,44,header,'button','mini-toggle');
    var nav=frame(12,80,w-24,240,0,'nav','mini-nav',false,'Workspace navigation');
    ['Dashboard','Projects','Analytics','Settings'].forEach(function(c,i){label(c,12,80+i*50,w-24,nav,'a',i===0?'mini-active':'mini-link',['▦','◇','▥','⚙'][i]);});
    return {nodes:nodes,height:h};
}

function floatingSidebar(w){
    var h=512, pad=16, inner=w-2*pad;
    var nodes=[{x:0,y:0,w:w,h:h,parent:-1,kind:'Frame',caption:'',semantic:'aside',uiType:'inset-sidebar',tint:'#ffffff',fill:'Solid',outline:'#e2e8f0',stroke:1,corner:16,shadow:8,padding:16,flow:'Column',mobileFlow:'Column'}];
    function label(c,y,parent,tag,type,icon,ink,fill,size){
        nodes.push({x:pad,y:y,w:inner,h:type==='inset-user'?52:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:icon,tint:ink,uiFill:fill||'',stroke:0,padding:0,corner:10,fontSize:size||14,weight:type==='inset-brand'||type==='inset-active'||type==='inset-user'?700:500});
    }
    label('Nova AI',16,0,'span','inset-brand','✦','#0f172a','',20);
    nodes.push({x:pad,y:80,w:inner,h:210,parent:0,kind:'Frame',caption:'',semantic:'nav',uiType:'inset-nav',uiLabel:'Nova workspace navigation',tint:'#ffffff',fill:'None',stroke:0,padding:0,flow:'Column',mobileFlow:'Column'});
    ['Overview','Analytics','Projects','Settings'].forEach(function(c,i){
        label(c,80+i*50,2,'a',i===0?'inset-active':'inset-link',['✧','▥','◇','⚙'][i],i===0?'#4338ca':'#475569',i===0?'#eef2ff':'');
    });
    label('Alex Rivera',h-68,0,'span','inset-user','AR','#0f172a','#f1f5f9');
    return {nodes:nodes,height:h};
}

function hoverRail(w){
    var item=miniRail(w), n=item.nodes;
    for(var i=0;i<n.length;i++)n[i].uiType=n[i].uiType.replace(/^mini-/,'hover-');
    n[0].uiType='hover-rail';n[0].uiLabel='Pulse Cloud sidebar';
    n[2].caption='Pulse Cloud';n[2].uiLabel='ϟ';n[2].w=w-24;
    n[3].parent=0;n[3].x=12;n[3].y=304;n[3].w=w-24;n[3].caption='Pin open';n[3].uiLabel='⚑';n[3].uiType='hover-pin';n[3].alignment='Left';
    n[4].h=200;
    ['Overview','Instances','Storage','Settings'].forEach(function(c,i){n[i+5].caption=c;});
    return item;
}

function treeSidebar(w){
    var h=484,pad=14,nodes=[];
    function frame(x,y,width,height,parent,tag,type,fill,label){
        var i=nodes.length;
        nodes.push({x:x,y:y,w:width,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:label||'',tint:fill||'#ffffff',fill:fill?'Solid':'None',outline:'#e5e7eb',stroke:parent<0?1:0,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function label(c,x,y,parent,tag,type,active){
        nodes.push({x:x,y:y,w:w-pad-x,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:active?'#1d4ed8':'#334155',uiFill:active?'#eff6ff':'',stroke:0,padding:0,corner:6,fontSize:type==='tree-title'?18:14,weight:type==='tree-link'?500:700});
    }
    function group(x,y,height,parent,title,open){
        var i=frame(x,y,w-pad-x,height,parent,'details',open?'tree-branch':'tree-branch-closed');
        label(title,x,y,i,'summary','tree-folder');
        nodes.push({x:x+5,y:y+44,w:1,h:height-44,parent:i,kind:'Rectangle',caption:'',semantic:'Auto',uiType:'tree-guide',tint:'#e2e8f0',fill:'Solid',stroke:0,padding:0});
        return frame(x+14,y+44,w-pad-x-14,height-44,i,'div','tree-children');
    }
    frame(0,0,w,h,-1,'aside','tree-sidebar','#ffffff');
    label('Documentation',pad,10,0,'span','tree-title');
    var nav=frame(pad,56,w-2*pad,412,0,'nav','tree-nav',null,'Documentation navigation');
    label('Overview',pad,56,nav,'a','tree-link');
    var core=group(pad,102,220,nav,'Core Features',true);
    label('Architecture',pad+14,146,core,'a','tree-link');
    var model=group(pad+14,190,132,core,'Data Model',true);
    label('Schemas',pad+28,234,model,'a','tree-active',true);
    label('Migrations',pad+28,278,model,'a','tree-link');
    var api=group(pad,328,132,nav,'API Reference',false);
    label('Authentication',pad+14,372,api,'a','tree-link');
    label('Webhooks',pad+14,416,api,'a','tree-link');
    return {nodes:nodes,height:h};
}

function dualRail(w){
    var h=500, nodes=[];
    function frame(x,y,width,height,parent,tag,type,fill,label){
        var i=nodes.length;
        nodes.push({x:x,y:y,w:width,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:label||'',tint:fill,fill:'Solid',stroke:0,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function label(c,x,y,width,parent,tag,type,ink,fill,name){
        nodes.push({x:x,y:y,w:width,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:name||'',tint:ink,uiFill:fill||'',stroke:0,padding:0,corner:8,fontSize:type==='dual-module'?20:14,alignment:type==='dual-module'||type==='dual-avatar'||type==='dual-toggle'?'Center':'Left',weight:type==='dual-heading'||type==='dual-current'?700:500});
    }
    frame(0,0,w,h,-1,'aside','dual-shell','#f8fafc');
    var rail=frame(0,0,64,h,0,'div','dual-primary','#111827');
    ['Home','Messages','Analytics','Settings'].forEach(function(name,i){label(['⌂','✉','▥','⚙'][i],10,14+i*52,44,rail,'button','dual-module','#ffffff',i===0?'#374151':'',name);});
    label('JD',10,h-60,44,rail,'span','dual-avatar','#e0e7ff','#3730a3');
    var panel=frame(64,0,w-64,h,0,'div','dual-secondary','#f8fafc');
    label('Design Team',78,14,w-142,panel,'span','dual-heading','#0f172a');
    label('‹',w-54,14,44,panel,'button','dual-toggle','#334155','#e2e8f0','Collapse contextual panel');
    var nav=frame(78,72,w-92,204,panel,'nav','dual-links','#f8fafc','Contextual navigation');
    label('CHANNELS',78,72,w-92,nav,'h2','dual-group','#64748b');
    ['# general','# design-systems','# ui-reviews'].forEach(function(c,i){label(c,78,112+i*48,w-92,nav,'a',i===0?'dual-current':'dual-link','#334155',i===0?'#e2e8f0':'');});
    return {nodes:nodes,height:h};
}

function drilldown(w){
    var h=668,pad=14,nodes=[];
    function frame(y,height,parent,tag,type,key){
        var i=nodes.length;
        nodes.push({x:0,y:y,w:w,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:key||'',tint:'#ffffff',fill:'Solid',outline:'#e5e7eb',stroke:1,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function item(c,y,parent,tag,type,target){
        nodes.push({x:pad,y:y,w:w-2*pad,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:target||'',tint:type==='drill-back'?'#1d4ed8':'#334155',uiFill:type==='drill-next'?'#eff6ff':'',stroke:0,padding:0,corner:8,fontSize:type==='drill-title'?18:14,weight:type==='drill-title'||type==='drill-next'?700:500});
    }
    frame(0,h,-1,'aside','drill-sidebar');
    var root=frame(0,196,0,'nav','drill-panel','settings');
    item('Settings',8,root,'h2','drill-title');
    item('General',52,root,'a','drill-link');
    item('Team & Permissions',96,root,'button','drill-next','team');
    item('Billing',140,root,'a','drill-link');
    var team=frame(206,234,0,'nav','drill-panel','team');
    item('← Back to Settings',214,team,'button','drill-back','settings');
    item('Team & Permissions',258,team,'h2','drill-title');
    item('Members',302,team,'a','drill-link');
    item('Roles',346,team,'a','drill-link');
    item('SSO & Security',390,team,'button','drill-next','security');
    var security=frame(450,218,0,'nav','drill-panel','security');
    item('← Back to Team & Permissions',458,security,'button','drill-back','team');
    item('SSO & Security',502,security,'h2','drill-title');
    item('Single sign-on',546,security,'a','drill-link');
    item('Audit log',590,security,'a','drill-link');
    return {nodes:nodes,height:h};
}

function facets(w){
    var nodes=[], pad=16, inner=w-32, h=648;
    function frame(y,height,parent,tag,type){
        var i=nodes.length;
        nodes.push({x:parent<0?0:pad,y:y,w:parent<0?w:inner,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,tint:'#ffffff',fill:'Solid',outline:'#e2e8f0',stroke:parent<0?1:0,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function label(c,x,y,width,height,parent,tag,type,meta,fill){
        nodes.push({x:x,y:y,w:width,h:height,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,uiLabel:meta||'',uiFill:fill||'',tint:type==='facet-clear'?'#1d4ed8':'#0f172a',stroke:0,padding:0,corner:8,fontSize:type==='facet-heading'?20:14,weight:type==='facet-heading'||type==='facet-summary'?700:500});
    }
    frame(0,h,-1,'aside','facet-sidebar');
    label('Filters',pad,8,104,44,0,'h2','facet-heading');
    label('Clear all',w-pad-60,8,60,44,0,'button','facet-clear');
    var price=frame(60,124,0,'details','facet-group');
    label('Price range',pad,60,inner,36,price,'summary','facet-summary');
    label('$ 0',pad,100,(inner-8)/2,36,price,'span','facet-min','Minimum price','#f1f5f9');
    label('$ 500',pad+(inner+8)/2,100,(inner-8)/2,36,price,'span','facet-max','Maximum price','#f1f5f9');
    label('● ━━━━━━━━━━ ●',pad,140,inner,32,price,'span','facet-range');
    var brand=frame(190,272,0,'details','facet-group');
    label('Brand',pad,190,inner,36,brand,'summary','facet-summary');
    ['Acme Gear','Northline','Veloce','Summit','Pioneer','Orbit','Meridian'].forEach(function(c,i){
        label(c,pad,228+30*i,inner,30,brand,'span',i<5?'facet-brand':'facet-extra',['48','31','19','16','12','9','6'][i]);
    });
    var color=frame(472,86,0,'details','facet-group');
    label('Color',pad,472,inner,36,color,'summary','facet-summary');
    ['Black','Blue','Green'].forEach(function(c,i){label(c,pad+i*56,512,48,36,color,'button','facet-swatch',['#111827','#2563eb','#16a34a'][i],['#111827','#2563eb','#16a34a'][i]);nodes[nodes.length-1].tint='#ffffff';nodes[nodes.length-1].fontSize=11;});
    var stock=frame(568,76,0,'details','facet-group');
    label('Availability',pad,568,inner,36,stock,'summary','facet-summary');
    label('In stock only',pad,604,inner,36,stock,'span','facet-stock');
    return {nodes:nodes,height:h};
}

function tocRail(w){
    var nodes=[{x:0,y:0,w:w,h:204,parent:-1,kind:'Frame',caption:'',semantic:'aside',uiType:'toc-rail',tint:'#ffffff',fill:'Solid',stroke:0,padding:0,flow:'Column',mobileFlow:'Column'}];
    function text(c,x,y,parent,tag,type,ink){
        nodes.push({x:x,y:y,w:w-x-12,h:40,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:ink,stroke:0,padding:0,fontSize:14,weight:type==='toc-title'||type==='toc-active'?700:500});
    }
    text('On this page',12,8,0,'span','toc-title','#0f172a');
    nodes.push({x:12,y:50,w:w-24,h:144,parent:0,kind:'Frame',caption:'',semantic:'nav',uiType:'toc-links',uiLabel:'On this page',tint:'#ffffff',fill:'None',stroke:0,padding:0,flow:'Column',mobileFlow:'Column'});
    nodes.push({x:12,y:56,w:2,h:126,parent:2,kind:'Rectangle',caption:'',semantic:'Auto',uiType:'toc-guide',tint:'#e5e7eb',fill:'Solid',stroke:0,padding:0});
    nodes.push({x:12,y:56,w:2,h:42,parent:2,kind:'Rectangle',caption:'',semantic:'Auto',uiType:'toc-marker',tint:'#2563eb',fill:'Solid',stroke:0,padding:0});
    text('Introduction',26,56,2,'a','toc-active','#1d4ed8');
    text('Quick Setup',40,98,2,'a','toc-sub','#64748b');
    text('Usage Guide',26,140,2,'a','toc-link','#475569');
    return {nodes:nodes,height:204};
}

function offCanvas(w){
    var nodes=[];
    function frame(y,height,parent,tag,type,fill,label){
        var i=nodes.length;
        nodes.push({x:0,y:y,w:w,h:height,parent:parent,kind:'Frame',caption:'',semantic:tag,uiType:type,uiLabel:label||'',tint:fill||'#ffffff',fill:fill?'Solid':'None',outline:'#e2e8f0',stroke:fill?1:0,corner:fill?12:0,shadow:fill?8:0,padding:0,flow:'Column',mobileFlow:'Column'});
        return i;
    }
    function text(c,x,y,width,parent,tag,type,ink,fill){
        nodes.push({x:x,y:y,w:width,h:44,parent:parent,kind:'Text',caption:c,semantic:tag,uiType:type,tint:ink,uiFill:fill||'',stroke:0,padding:0,corner:8,fontSize:type==='offcanvas-brand'?18:14,weight:type==='offcanvas-brand'||type==='offcanvas-current'?700:500,alignment:type==='offcanvas-trigger'||type==='offcanvas-close'?'Center':'Left'});
    }
    frame(0,48,-1,'div','offcanvas-shell');
    text('☰  Menu',0,0,96,0,'button','offcanvas-trigger','#ffffff','#0f172a');
    var drawer=frame(56,330,0,'dialog','offcanvas-drawer','#ffffff','Workspace menu');
    text('Workspace',16,68,w-88,drawer,'span','offcanvas-brand','#0f172a');
    text('×',w-60,68,44,drawer,'button','offcanvas-close','#334155','#f1f5f9');
    var nav=nodes.length;
    nodes.push({x:16,y:124,w:w-32,h:210,parent:drawer,kind:'Frame',caption:'',semantic:'nav',uiType:'offcanvas-links',uiLabel:'Workspace navigation',tint:'#ffffff',fill:'None',stroke:0,padding:0,flow:'Column',mobileFlow:'Column'});
    ['Dashboard','Projects','Team','Settings'].forEach(function(c,i){text(c,16,124+i*50,w-32,nav,'a',i===0?'offcanvas-current':'offcanvas-link',i===0?'#1d4ed8':'#334155',i===0?'#eff6ff':'');});
    return {nodes:nodes,height:386};
}

// Icon aliases resolve to Google Material Symbols SVGs, never icon-font ligatures.
function iconSpec(n){
    var r=n.uiType||'', c=n.caption||'', symbol=n.uiLabel||'';
    var only={
        'command-bell':['bell','Notifications'],'promo-dismiss':['x','Dismiss announcement'],
        'workspace-toggle':['panel-left','Toggle workspace sidebar'],'mini-toggle':['panel-left-close','Toggle sidebar'],
        'dual-toggle':['chevron-left','Collapse contextual panel'],'offcanvas-close':['x','Close menu'],
        'facet-stock':['toggle-left',null]
    };
    if(only[r])return {name:only[r][0],caption:r==='facet-stock'?c:'',label:only[r][1],side:r==='facet-stock'?'start':'center'};
    if(r==='command-trigger')return {name:'search',caption:c,side:'start'};
    var ends={'trigger-button':'menu','dropdown-trigger':'chevron-down','mega-trigger':'chevron-down','tree-folder':'chevron-down','drill-next':'chevron-right'};
    if(ends[r])return {name:ends[r],caption:c,side:'end'};
    if(r==='editorial-close'||r==='offcanvas-trigger'||r==='drill-back')return {name:r==='editorial-close'?'x':r==='offcanvas-trigger'?'menu':'arrow-left',caption:c.replace(/^[☰←]\s*|\s*×$/g,'').trim(),side:r==='editorial-close'?'end':'start'};
    if(r==='editorial-social'||/\s[→↗]$/.test(c))return {name:/↗$/.test(c)?'arrow-up-right':'arrow-right',caption:c.replace(/\s[→↗]$/,''),side:'end'};
    if(r==='dual-module')return {name:({Home:'house',Messages:'mail',Analytics:'chart-no-axes-column',Settings:'settings'})[symbol],caption:'',label:symbol,side:'center'};
    if(r.indexOf('kit-')===0){
        if(symbol)return {name:({'More actions':'ellipsis','Search':'search','Add item':'plus','Create item':'plus'})[symbol],caption:'',label:symbol,side:'center'};
        if(/^＋/.test(c))return {name:'plus',caption:c.replace(/^＋\s*/,''),side:'start'};
        if(r==='kit-busy')return {name:'loader-circle',caption:c,side:'start'};
    }
    if(r==='facet-brand'||r==='facet-extra')return {name:'square',caption:c,side:'start'};
    if(/^(dock|mini|inset|hover)-/.test(r)&&symbol&&!/^[A-Z]{2}$/.test(symbol)){
        var byCaption={'Dashboard':'layout-dashboard','Overview':'layout-dashboard','Customers':'users','Products':'package','Reports':'chart-no-axes-column','Activity':'activity','Members':'users','Billing':'credit-card','Settings':'settings','Help center':'circle-question-mark','Projects':'folder','Analytics':'chart-no-axes-column','Pin open':'pin','Instances':'server','Storage':'database','Pulse Cloud':'zap','Nova AI':'sparkles','Acme':'panels-top-left','Acme Workspace':'panels-top-left'};
        return {name:byCaption[c],caption:c,side:'start',clearMeta:true};
    }
    return null;
}
