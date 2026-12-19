"""Opt-in component presentation/layout rules for exported prototypes."""
import html
import json

from .twins import reconcile_twin

OPTIONS = {
    'state': ('default','disabled','error','success','loading'),
    'position': ('parent','fixed','sticky'),
    'overflow': ('default','clip','horizontal','vertical','both'),
    'width': ('default','hug','fill','fixed'), 'height': ('default','hug','fill','fixed'),
    'x': ('default','start','end','center','scale'), 'y': ('default','start','end','center','scale'),
}
# Entrance-motion presets shared by the live controller, the dialog and project validation.
MOTION_PRESETS = (('fade', 'Fade in'), ('slide', 'Slide up'), ('pulse', 'Pulse'))


def settings(obj):
    raw=reconcile_twin(obj.get('behaviour'),obj.get('behaviourJson'),'behaviourJson')
    result={key:raw[key] for key,choices in OPTIONS.items() if raw.get(key) in choices[1:]}
    if raw.get('feedback') is True:result['feedback']=True
    if result.get('position')=='sticky':
        try:result['inset']=max(0,min(999,int(float(raw.get('inset',0)))))
        except (ValueError,TypeError):result['inset']=0
        result['edge']='bottom' if raw.get('edge')=='bottom' else 'top'
    return result


def attributes(obj,width,height,capture):
    result=settings(obj)
    attrs=''
    if result:
        attrs+=' data-behaviour="'+html.escape(json.dumps(result,separators=(',',':')),quote=True)+'"'
    if capture:
        dimensions=[float(obj.get(k,0))*size for k,size in zip(('sx','sy','sw','sh'),(width,height,width,height))]
        attrs+=' data-design-box="'+','.join(f'{v:.8f}' for v in dimensions)+'"'
    return attrs


CSS = '''
.beh-feedback { transition: filter 110ms ease; }
@media(hover:hover) {.beh-feedback:not([aria-disabled=true]):hover { filter:brightness(.88); }}
.beh-feedback:not([aria-disabled=true]):active { filter:brightness(.72); }
.beh-feedback:focus-visible, .beh-feedback:focus-within {outline:2px solid #2684ff!important;outline-offset:2px}
[data-component-state=disabled] {opacity:.48!important;cursor:not-allowed!important}
[data-component-state=loading] {cursor:progress!important}
[data-component-state=error] {outline:2px solid #dc2626!important;outline-offset:1px}
[data-component-state=success] {outline:2px solid #15803d!important;outline-offset:1px}
[data-component-state=loading]::after {content:"";position:absolute;right:8px;top:50%;translate:0 -50%;width:.85em;height:.85em;
 border:2px solid currentColor;border-inline-end-color:transparent;border-radius:50%;animation:beh-spin .8s linear infinite;pointer-events:none}
@keyframes beh-spin {to {rotate:360deg}}
@media(prefers-reduced-motion:reduce){.beh-feedback{transition:none}[data-component-state=loading]::after{animation:none}}
.canvas-page .canvas-item {position:absolute;display:block;margin:0;min-width:0;min-height:0;max-width:none;max-height:none}
.canvas-page .canvas-item.beh-moving {translate:0 var(--beh-scroll,0px)}
.beh-overflow-horizontal,.beh-overflow-both {flex-wrap:nowrap!important}
.beh-overflow-horizontal > .object,.beh-overflow-vertical > .object,.beh-overflow-both > .object {flex-shrink:0!important}
'''

RUNTIME = r'''
(() => {
  const canvas=document.querySelector('.canvas-page'), page=canvas||document.querySelector('.page');
  if(!page)return;
  const nodes=[...page.querySelectorAll('[data-anchor-id]')], byID=new Map(nodes.map(el=>[el.dataset.anchorId,el]));
  const config=new Map(nodes.filter(el=>el.hasAttribute('data-behaviour')).map(el=>[el,JSON.parse(el.dataset.behaviour)]));
  const boxes=new Map(nodes.filter(el=>el.dataset.designBox).map(el=>[el,el.dataset.designBox.split(',').map(Number)]));
  const parent=el=>byID.get(el.dataset.parentId);
  const ancestors=el=>{const chain=[];for(let p=parent(el);p&&p!==el&&!chain.includes(p);p=parent(p))chain.push(p);return chain;};
  const style=(el,prop,value)=>{if(el.style.getPropertyValue(prop)!==value)el.style.setProperty(prop,value);};
  const authoredDisabled=new WeakMap(), managedTab=new WeakMap();
  function enabled(el){
    const layer=el.closest('[data-anchor-id]');
    return !el.closest('[data-component-state=disabled],[data-component-state=loading]') &&
      (!layer||!ancestors(layer).some(a=>['disabled','loading'].includes(a.dataset.componentState)));
  }
  function setState(el,state){
    if(!el||!['default','disabled','error','success','loading'].includes(state))return;
    el.dataset.componentState=state;
    const blocked=state==='disabled'||state==='loading';
    if(blocked)el.setAttribute('aria-disabled','true');else el.removeAttribute('aria-disabled');
    if(state==='loading')el.setAttribute('aria-busy','true');else el.removeAttribute('aria-busy');
    const controls=[...el.querySelectorAll('input,button,select,textarea')];
    if(el.matches('input,button,select,textarea'))controls.unshift(el);
    for(const c of controls){if(!authoredDisabled.has(c))authoredDisabled.set(c,c.disabled);c.disabled=blocked||authoredDisabled.get(c);}
    if(!el.matches('input,button,select,textarea')){
      if(blocked){if(!managedTab.has(el))managedTab.set(el,el.getAttribute('tabindex'));el.tabIndex=-1;}
      else if(managedTab.has(el)){const tab=managedTab.get(el);if(tab===null)el.removeAttribute('tabindex');else el.setAttribute('tabindex',tab);managedTab.delete(el);}
    }
    if(state==='error')el.setAttribute('aria-invalid','true');else el.removeAttribute('aria-invalid');
  }
  window.panelElementState={set:setState,enabled};
  for(const event of ['click','dblclick','keydown','pointerdown','pointerup'])document.addEventListener(event,e=>{
    if(e.target instanceof Element&&!enabled(e.target)){e.preventDefault();e.stopImmediatePropagation();}
  },true);
  const overflow={clip:['hidden','hidden'],horizontal:['auto','hidden'],vertical:['hidden','auto'],both:['auto','auto']};
  const movers=[], containers=new Map();
  for(const [el,d] of config){
    if(d.feedback)el.classList.add('beh-feedback');
    if(d.state)setState(el,d.state);
    if(d.overflow){
      const [x,y]=overflow[d.overflow];style(el,'overflow-x',x);style(el,'overflow-y',y);
      el.classList.add('beh-overflow-'+d.overflow);
      if(d.overflow!=='clip'&&!el.hasAttribute('tabindex')&&!el.matches('a,button,input,select,textarea')){
        el.tabIndex=0;el.setAttribute('role','region');el.setAttribute('aria-label',el.dataset.label||'Scrollable content');
      }
    }
    if(d.position)movers.push(el);
  }
  if(!canvas){
    for(const [el,d] of config){
      for(const axis of ['width','height']){
        if(d[axis]==='fixed'&&boxes.has(el))style(el,axis,boxes.get(el)[axis==='width'?2:3]+'px');
        if(d[axis]==='hug')style(el,axis,'max-content');
        if(d[axis]==='fill')style(el,axis,'100%');
        const pin=d[axis==='width'?'x':'y'], i=axis==='width'?2:3;
        if(!d[axis]&&pin==='scale'&&boxes.has(el)){
          const outer=boxes.get(parent(el));const design=outer?outer[i]:(i===2?DESIGN_WIDTH:DESIGN_HEIGHT);
          if(design)style(el,axis,Math.max(0,boxes.get(el)[i]*100/design)+'%');
        }
      }
      if(d.x==='center'||d.x==='end'||d.x==='start'){
        const horizontal={center:'center',end:'end',start:'start'}[d.x];
        style(el,'justify-self',horizontal);
        if(!el.matches('.frame')){
          style(el,'margin-inline-start',d.x==='start'?'0':'auto');
          style(el,'margin-inline-end',d.x==='end'?'0':'auto');
        }
      }
      if(d.y==='center'||d.y==='end'||d.y==='start')style(el,'align-self',{center:'center',end:'end',start:'start'}[d.y]);
      if(d.position==='sticky'){style(el,'position','sticky');style(el,d.edge==='bottom'?'bottom':'top',(d.inset||0)+'px');style(el,'z-index','20');}
      if(d.position==='fixed'){
        const r=el.getBoundingClientRect();style(el,'position','fixed');style(el,'top',r.top+'px');style(el,'left',r.left+'px');style(el,'z-index','21');
        if(!d.width)style(el,'width',r.width+'px');if(!d.height)style(el,'height',r.height+'px');
      }
    }
    return;
  }
  // Canvas layers use page-global coordinates. Attach only descendants of opted-in
  // clipping/scrolling containers, translating them into that container's coordinates.
  for(const el of nodes){
    const chain=ancestors(el), fixed=[el,...chain].find(p=>config.get(p)?.position==='fixed');
    const limit=fixed?chain.indexOf(fixed):chain.length-1;
    const container=el===fixed?null:chain.find((p,i)=>i<=limit&&config.get(p)?.overflow&&boxes.has(p));
    if(!container||!boxes.has(el))continue;
    containers.set(el,container);container.appendChild(el);
  }
  for(const el of movers){el.classList.add('beh-moving');style(el,'z-index',config.get(el).position==='fixed'?'32':'31');}
  const topAdjusted=nodes.filter(el=>boxes.has(el)).sort((a,b)=>ancestors(a).length-ancestors(b).length);
  const stageScale=()=>canvas.getBoundingClientRect().width/canvas.offsetWidth||1;
  const layout=new Map();
  function fit(){
    const scale=stageScale();layout.clear();
    for(const el of topAdjusted){
      const original=boxes.get(el), originalParent=parent(el), outer=boxes.get(originalParent);
      const d=config.get(el)||{}, container=containers.get(el);
      const p=outer&&layout.get(originalParent), c=container&&layout.get(container);
      const sizeOptions=!!(d.width||d.height||d.x||d.y);
      const relevant=sizeOptions||!!container||!!p?.changed;
      let position=[original[0]+(p?p.x-outer[0]:0),original[1]+(p?p.y-outer[1]:0)];
      let size=[original[2],original[3]];
      const parentOriginal=outer?[outer[2],outer[3]]:[canvas.offsetWidth,canvas.offsetHeight];
      const parentSize=p?[p.w,p.h]:parentOriginal;
      // An edge-constrained page item measures against the visible viewport,
      // while the default artboard and its scrolling height remain untouched.
      const viewportHeight=document.documentElement.clientHeight;
      for(let i=0;i<2;i++){
        const dimension=i===0?'width':'height', align=d[i===0?'x':'y'], mode=d[dimension];
        const pageVertical=i===1&&!p&&!!align;
        const physical=p?parentSize[i]*scale:(i===0?canvas.getBoundingClientRect().width:viewportHeight);
        const origSize=pageVertical?Math.min(parentOriginal[i],Number(canvas.dataset.designViewport)||810):parentOriginal[i];
        const innerOrig=original[i]-(outer?outer[i]:0), start=p?(i===0?p.x:p.y):0;
        if(mode==='fixed')size[i]=original[i+2]/scale;
        if(mode==='fill')size[i]=Math.max(0,physical/scale);
        if(mode==='hug'){
          const direct=el.classList.contains('frame')?nodes.filter(n=>parent(n)===el&&boxes.has(n)):[];
          if(direct.length){
            size[i]=Math.max(1,...direct.map(n=>{const b=boxes.get(n);return b[i]-original[i]+b[i+2];}));
          }else{
            style(el,dimension,'max-content');
            size[i]=Math.max(1,el[i===0?'offsetWidth':'offsetHeight']);
          }
        }
        if(mode==='fill')position[i]=start;
        else if(align==='start')position[i]=start+innerOrig/scale;
        else if(align==='end')position[i]=start+physical/scale-(origSize-innerOrig-original[i+2])/scale-size[i];
        else if(align==='center')position[i]=start+physical/(2*scale)+(innerOrig+original[i+2]/2-origSize/2)/scale-size[i]/2;
        else if(align==='scale'){
          const ratio=physical/(Math.max(1,origSize)*scale);
          position[i]=start+innerOrig*ratio;
          if(!mode)size[i]=original[i+2]*ratio;
        }
      }
      layout.set(el,{x:position[0],y:position[1],w:size[0],h:size[1],changed:relevant});
      if(relevant){
        style(el,'left',(position[0]-(c?.x||0))+'px');style(el,'top',(position[1]-(c?.y||0))+'px');
        style(el,'width',size[0]+'px');style(el,'height',size[1]+'px');
      }
    }
    placeScroll();
  }
  let frame=0;
  function placeScroll(){
    if(!movers.length)return;
    const scale=stageScale(), documentTop=canvas.getBoundingClientRect().top+window.scrollY;
    const shifts=new Map();
    for(const el of topAdjusted){
      const d=config.get(el)||{}, own=layout.get(el), container=containers.get(el), c=container&&layout.get(container);
      const outer=ancestors(el).find(p=>shifts.has(p));
      let dy=0;
      if(d.position==='fixed')dy=(window.scrollY-documentTop)/scale;
      else if(d.position==='sticky') {
        if(d.edge==='bottom'){
          // Pin at the bottom edge of the visible scroll area.
          const bottom=container?container.scrollTop+container.clientHeight:
            (window.scrollY-documentTop)/scale+window.innerHeight/scale;
          dy=Math.max(0,bottom-(d.inset||0)/scale-(own.y+own.h));
        } else {
          dy=container?Math.max(0,container.scrollTop+(d.inset||0)/scale-(own.y-c.y)):
            Math.max(0,(window.scrollY-documentTop+(d.inset||0))/scale-own.y);
        }
        // Stop sticky at the bottom of its frame/dependent scroll content.
        const p=parent(el), b=p&&layout.get(p);
        if(b&&p!==container)dy=Math.min(dy,Math.max(0,b.y+b.h-own.y-own.h));
      } else if(outer&&!outer.contains(el))dy=shifts.get(outer);
      if(d.position||dy||el.classList.contains('beh-moving')){
        shifts.set(el,dy);el.classList.add('beh-moving');style(el,'--beh-scroll',dy+'px');
        if(outer&&!outer.contains(el)&&!d.position)style(el,'z-index',outer.style.zIndex);
      }
    }
  }
  fit();
  if(window.ResizeObserver)new ResizeObserver(fit).observe(canvas.parentElement);
  window.addEventListener('resize',fit);
  document.addEventListener('scroll',()=>{if(!frame)frame=requestAnimationFrame(()=>{frame=0;placeScroll();});},true);
  if(document.fonts)document.fonts.ready.then(fit);
})();
'''
