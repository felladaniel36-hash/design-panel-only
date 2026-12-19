"""Validation and browser runtime for exported prototype interactions.

What an interaction *is* (triggers, actions, their fields and limits) lives in
action_schema.json. This module only (1) cleans saved data against that schema
and (2) holds one small runtime handler per action.
"""
import html
import json
from pathlib import Path
from urllib.parse import urlsplit

from .twins import reconcile_twin

SCHEMA = json.loads(Path(__file__).with_name('action_schema.json').read_text(encoding='utf-8'))
FIELDS = SCHEMA['fields']
TRIGGERS = {t['id'] for t in SCHEMA['triggers']}
ACTIONS = {a['id'] for a in SCHEMA['actions']}
TRANSITIONS = {o['id'] for o in FIELDS['transition']['options']}
MOMENTARY = [a['id'] for a in SCHEMA['actions'] if a.get('momentary')]
ITEM_SCOPED_ACTIONS = frozenset(('anchor', 'overlay-open', 'overlay-swap', 'change', 'state', 'toast'))


def web_url(value):
    if not isinstance(value,str) or any(ord(c)<32 for c in value):return ''
    try:
        u=urlsplit(value.strip())
        return value.strip() if u.scheme in ('http','https') and u.hostname and '@' not in u.netloc and u.username is None and u.password is None else ''
    except ValueError:return ''


def _clean(spec,raw):
    """Coerce one saved value to what its schema field allows."""
    kind=spec['type']
    base=spec.get('base','')
    if kind in ('number','decimal'):
        try:return max(spec['min'],min(spec['max'],float(raw)))
        except (ValueError,TypeError,OverflowError):return float(base)
    if kind=='choice':
        return raw if isinstance(raw,str) and raw in {o['id'] for o in spec['options']} else base
    if spec.get('format')=='url':return web_url(raw)
    return str(raw)[:500]  # text, page id, item id


def event_data(obj):
    source=reconcile_twin(obj.get('event'),obj.get('eventJson'),'eventJson')
    action=source.get('targetType')
    if not isinstance(action,str) or action not in ACTIONS:return {}
    result={key:_clean(spec,source.get(key,spec.get('base',''))) for key,spec in FIELDS.items()}
    result['targetType']=action
    trigger=source.get('trigger')
    result['trigger']=trigger if isinstance(trigger,str) and trigger in TRIGGERS else 'click'
    return result


def attributes(obj):
    d=event_data(obj)
    return ' data-prototype="'+html.escape(json.dumps(d,separators=(',',':')),quote=True)+'"' if d else ''


def video(obj):
    d=event_data(obj)
    return ('<video controls playsinline preload="metadata" src="'+html.escape(d['videoUrl'],quote=True)+'"></video>'
            if d.get('trigger') in ('video-time','video-end') and d.get('videoUrl') else '')

_RUNTIME = r'''
  const MOMENTARY=new Set(ACTION_META.momentary);  // actions allowed on While hovering / While pressing
  const entries=[...document.querySelectorAll('[data-prototype]')];
  const data=el=>el && JSON.parse(el.dataset.prototype);
  const values=new Map();
VALUES_INIT
  // Pass a bounded variable snapshot between pages through sessionStorage.
  const snapshot=()=>[...values].slice(0,100);
  const taken=(key)=>{try{const v=sessionStorage.getItem(key);if(v!==null)sessionStorage.removeItem(key);return v;}catch(e){return null;}};
  const persist=(extra)=>{try{sessionStorage.setItem('panel-values',JSON.stringify(snapshot()));
    sessionStorage.setItem('panel-transition',JSON.stringify(extra&&extra.transition||null));
    sessionStorage.setItem('panel-match',JSON.stringify(extra&&extra.match||[]));
    sessionStorage.setItem('panel-anchor',extra&&extra.anchor||'');}catch(e){}};
  const find=(id)=>[...document.querySelectorAll('[data-anchor-id]')].find(el=>el.dataset.anchorId===page+'/'+id);
  const itemScoped=new Set(ITEM_SCOPED_META);
  const targetFor=d=>d&&(!itemScoped.has(d.targetType)||!d.targetPageId||d.targetPageId===page)?find(d.targetId):null;
  const members=el=>{
    const result=new Set([el]);
    const flat=[...document.querySelectorAll('[data-parent-id]')];
    let changed=true;
    while(changed){changed=false;const ids=new Set([...result].map(e=>e.dataset.anchorId));
      for(const candidate of flat)if(ids.has(candidate.dataset.parentId)&&!result.has(candidate)){result.add(candidate);changed=true;}}
    return [...result];
  };
  function effect(element,d,fromRect){
    if(!element || !element.animate || d.transition==='instant' || motion()==='instant')return;
    const x={left:'-100%',right:'100%',up:'0',down:'0'}[d.direction];
    const y={left:'0',right:'0',up:'-100%',down:'100%'}[d.direction];
    const travel=`translate(${x},${y})`;
    let frames=[{opacity:0},{opacity:1}];
    if(d.transition==='smart'&&fromRect){
      const r=element.getBoundingClientRect(), cs=getComputedStyle(element).transform;
      const canvas=element.closest('.canvas-page'), scale=canvas?canvas.getBoundingClientRect().width/canvas.offsetWidth:1;
      if(r.width&&r.height&&scale)frames=[{transform:`translate(${(fromRect.x-r.x)/scale}px,${(fromRect.y-r.y)/scale}px) scale(${fromRect.width/r.width},${fromRect.height/r.height}) ${cs==='none'?'':cs}`,transformOrigin:'top left'},{transform:cs}];
    } else if(d.transition==='scale'){
      frames=[{opacity:0,scale:.92},{opacity:1,scale:1}];
    } else if(d.transition!=='dissolve'&&d.transition!=='smart') {
      frames=d.transition.endsWith('-out')?[{opacity:.35,translate:`${x} ${y}`},{opacity:1,translate:'0 0'}]:[{opacity:.65,translate:`${x} ${y}`},{opacity:1,translate:'0 0'}];
    }
    element.animate(frames,{duration:d.duration,easing:'ease-out'});
  }
  function matchingLayers(){
    const layers=[...document.querySelectorAll('[data-label]')].filter(el=>el.getClientRects().length);
    const counts=new Map();for(const el of layers)counts.set(el.dataset.label,(counts.get(el.dataset.label)||0)+1);
    return layers.filter(el=>counts.get(el.dataset.label)===1).slice(0,180);
  }
  function geometry(){
    return matchingLayers().map(el=>{const r=el.getBoundingClientRect();return [el.dataset.label,r.x,r.y,r.width,r.height];});
  }
  function smartArrival(d,match){
    if(d?.transition!=='smart'||!Array.isArray(match))return;
    const previous=new Map(match.filter(row=>Array.isArray(row)&&row.length===5).map(([label,x,y,width,height])=>[label,{x,y,width,height}]));
    let count=0;
    for(const el of matchingLayers()){
      const from=previous.get(el.dataset.label);if(from){effect(el,d,from);count++;}
    }
    if(!count)effect(document.querySelector('main')||document.body,{...d,transition:'dissolve'});
  }
  const overlay=[];
  const hide=(group,yes)=>group.forEach(el=>{el.hidden=yes;el.classList.toggle('prototype-hidden',yes);});
  const hoverCancel=new Map();
  const variants=new Map(), overlayTargets=new Set();
  for(const el of entries){
    const d=data(el), target=targetFor(d);
    if(!target||target===el)continue;
    if(d.targetType==='change')variants.set(el,target);
    if(d.targetType==='overlay-open'||d.targetType==='overlay-swap')overlayTargets.add(target);
  }
  const initial=new Set(variants.values());
  // For a cycle (e.g. ON → OFF → ON), leave its first authored state visible.
  for(const el of entries){
    let cursor=el;const chain=[];
    while(variants.has(cursor)&&!chain.includes(cursor)){chain.push(cursor);cursor=variants.get(cursor);}
    if(chain.includes(cursor)){
      const cycle=chain.slice(chain.indexOf(cursor));initial.delete(entries.find(e=>cycle.includes(e)));
    }
  }
  for(const target of new Set([...initial,...overlayTargets]))hide(members(target),true);
  function closeOverlay(d){
    const group=overlay.pop();if(!group)return;
    const finish=()=>{if(!overlay.includes(group)){hide(group,true);group.forEach(e=>e.classList.remove('prototype-overlay'));window.wireframeHandoff?.closeModal(group[0]);}};
    if(d&&d.transition!=='instant'&&motion()!=='instant'){
      const dir={left:'-100% 0',right:'100% 0',up:'0 -100%',down:'0 100%'}[d.direction];
      const last=d.transition==='scale'?{opacity:0,scale:.92}:
        ['move-in','move-out','push','slide-in','slide-out'].includes(d.transition)?{opacity:0,translate:dir}:{opacity:0};
      group[0].animate([{opacity:1},last],{duration:d.duration,easing:'ease-in'}).finished.then(finish,finish);
    }else finish();
  }
  function navigate(next,anchor,d){
NAV_IMPL
  }
  window.addEventListener('wireframe-navigate',e=>{if(typeof e.detail==='string')navigate(e.detail,'',{transition:'instant',duration:0});});
  // One handler per action id (see action_schema.json). Each receives
  // {el: the clicked item, d: its settings, target: the target item, temporary: hover/press}.
  function openOverlay({el,d,target,temporary}){
    if(!target)return;
    if(d.targetType==='overlay-swap')closeOverlay();
    const group=members(target);if(overlay.some(g=>g[0]===target))return;
    hide(group,false);group.forEach(e=>e.classList.add('prototype-overlay'));overlay.push(group);effect(target,d);window.wireframeHandoff?.openModal(target,group,()=>closeOverlay(d));
    if(temporary)hoverCancel.set(el,()=>{const i=overlay.indexOf(group);if(i<0)return;overlay.splice(i,1);hide(group,true);group.forEach(e=>e.classList.remove('prototype-overlay'));window.wireframeHandoff?.closeModal(group[0]);});
  }
  function changeItem({el,d,target,temporary}){
    if(!target||target===el)return;
    const from=el.getBoundingClientRect(), source=members(el), dest=members(target);
    if(!temporary)hide(source,true);
    hide(dest,false);effect(target,d,from);
    if(temporary)hoverCancel.set(el,()=>hide(dest,true));
  }
  const goToPage=({d})=>navigate(d.targetPageId,'',d);
  const handlers={
    page:goToPage, anchor:({d})=>{if(!d.targetPageId||d.targetPageId===page)arrive(d.targetId,motion());},
    back:({d})=>{persist({transition:d,match:d.transition==='smart'?geometry():[]});history.back();},
    link:({d})=>{
      if(!d.url)return;
      if(d.linkTarget!=='same')window.open(d.url,'_blank','noopener,noreferrer');
      else window.location.assign(d.url);
    },
    'overlay-open':openOverlay, 'overlay-swap':openOverlay,
    'overlay-close':({d})=>closeOverlay(d),
    change:changeItem,
    state:({d,target})=>{if(target)window.panelElementState?.set(target,d.nextState);},
    toast:({d,target})=>{if(target)window.wireframeHandoff?.toast(target,d);},
    variable:({d})=>{
      if(d.variable)values.set(d.variable,d.operation==='add'?String((Number(values.get(d.variable))||0)+(Number(d.value)||0)):d.value);
    },
  };
  function activate(el, temporary=false){
    const d=data(el);if(!d||el.disabled||el.getAttribute('aria-disabled')==='true'||window.panelElementState?.enabled(el)===false)return;
    if(d.conditionKey && String(values.get(d.conditionKey)??'')!==d.conditionValue){
      if(!temporary&&d.elsePageId)navigate(d.elsePageId,'',d);return;
    }
    if(temporary&&!MOMENTARY.has(d.targetType))return;
    handlers[d.targetType]?.({el,d,target:targetFor(d),temporary});
  }
  function end(el){const undo=hoverCancel.get(el);if(undo){hoverCancel.delete(el);undo();}}
  // Canvas exports flatten parent/child into DOM siblings linked by
  // data-parent-id: a click on a card's visible text must reach the card's
  // action, so resolve interactive targets through that chain as well.
  const byId=new Map([...document.querySelectorAll('[data-anchor-id]')].map(el=>[el.dataset.anchorId,el]));
  const actionFor=e=>{
    if(!(e.target instanceof Element))return null;
    const hit=e.target.closest('[data-prototype]');
    if(hit)return hit;
    let node=e.target.closest('[data-parent-id]');
    for(let guard=0;node&&guard<32;guard++){
      const parent=byId.get(node.dataset.parentId);
      if(!parent)return null;
      if(parent.matches('[data-prototype]'))return parent;
      node=parent.matches('[data-parent-id]')?parent:null;
    }
    return null;
  };
  function bind(type,fn,capture=false){document.addEventListener(type,e=>{const el=actionFor(e);if(el)fn(e,el,data(el).trigger);},capture);}
  bind('click',(e,el,t)=>{
    if(e.target.closest('video'))return;
    e.preventDefault();e.stopImmediatePropagation();if(t==='click'||e.detail===0)activate(el);
  },true);
  bind('dblclick',(e,el,t)=>{if(t==='double-click'){e.preventDefault();activate(el);}},true);
  bind('pointerover',(e,el,t)=>{
    if(e.pointerType==='touch'||(e.relatedTarget instanceof Node&&el.contains(e.relatedTarget)))return;
    if(t==='pointer-enter')activate(el);else if(t==='hover')activate(el,true);
  });
  bind('pointerout',(e,el,t)=>{
    if(e.pointerType==='touch'||(e.relatedTarget instanceof Node&&el.contains(e.relatedTarget)))return;
    if(t==='pointer-leave')activate(el);else if(t==='hover')end(el);
  });
  const pointers=new Map();
  bind('pointerdown',(e,el,t)=>{
    if(e.button!==0)return;
    if(t==='pointer-down')activate(el);
    if(t==='press'||t==='drag'){
      pointers.set(e.pointerId,{el,t,x:e.clientX,y:e.clientY});
      if(t==='press')activate(el,true);
    }
  });
  document.addEventListener('pointermove',e=>{
    const p=pointers.get(e.pointerId);
    if(p?.t==='drag'&&Math.hypot(p.x-e.clientX,p.y-e.clientY)>=10){pointers.delete(e.pointerId);activate(p.el);}
  });
  for(const event of ['pointerup','pointercancel'])document.addEventListener(event,e=>{
    const p=pointers.get(e.pointerId);if(p){pointers.delete(e.pointerId);end(p.el);}
    const el=actionFor(e);if(event==='pointerup'&&data(el)?.trigger==='pointer-up')activate(el);
  });
  document.addEventListener('keydown',e=>{
    if(e.repeat)return;
    if(e.key==='Escape'){if(window.wireframeHandoff?.canEscape()!==false)closeOverlay();return;}
    if(e.target.closest('input,textarea,select,[contenteditable]'))return;
    const el=actionFor(e), key=[e.ctrlKey?'Ctrl':'',e.altKey?'Alt':'',e.shiftKey?'Shift':'',e.metaKey?'Meta':'',e.key===' '?'Space':e.key].filter(Boolean).join('+').toLowerCase();
    for(const entry of entries){const d=data(entry);if(d.trigger==='key'&&d.key.trim().toLowerCase()===key&&entry.getClientRects().length){e.preventDefault();activate(entry);return;}}
    if(el===e.target&&(e.key==='Enter'||e.key===' ')&&!['delay','video-time','video-end','hover','press'].includes(data(el).trigger)){e.preventDefault();activate(el);}
  });
  const gamepad=entries.filter(el=>data(el).trigger==='key'&&/^gamepad:\d+$/i.test(data(el).key));
  if(gamepad.length){
    const seen=new Map();
    function handleButtons(buttons){
      for(const el of gamepad){const n=Number(data(el).key.split(':')[1]), down=buttons.includes(n);
        if(down&&!seen.get(el)&&el.getClientRects().length)activate(el);seen.set(el,down);}
    }
    setInterval(()=>{
      let pads=[];try{pads=navigator.getGamepads?.()||[];}catch{}
      handleButtons(Array.from(pads).flatMap(p=>p?Array.from(p.buttons).flatMap((b,i)=>b.pressed?[i]:[]):[]));
    },60);
  }
  function start(){
    for(const el of entries){
      const d=data(el);
      if(d.trigger==='delay')setTimeout(()=>{if(el.getClientRects().length)activate(el);},d.delay);
      const video=el.querySelector('video');if(!video)continue;
      if(d.trigger==='video-end')video.addEventListener('ended',()=>activate(el));
      if(d.trigger==='video-time'){let wasBelow=true;video.addEventListener('timeupdate',()=>{const below=video.currentTime<d.videoTime;if(wasBelow&&!below)activate(el);wasBelow=below;});}
    }
  }
  // Standalone arrival: restore the cross-page snapshot, honour arrival anchors
  // (URL hash or stored anchor), replay Smart Animate geometry and start.
  (function boot(){
    let transition=null, match=[];
    try{
      const t=taken('panel-transition'); transition=t?JSON.parse(t):null;
      const m=taken('panel-match'); match=m?JSON.parse(m):[];
    }catch(e){}
    let anchor=taken('panel-anchor')||'';
    if(!anchor&&location.hash){try{anchor=decodeURIComponent(location.hash.slice(1));}catch(e){}}
    arrive(anchor,'instant');
    smartArrival(transition,match);
    start();
  })();
'''

VALUES_INIT = ("  try{const saved=sessionStorage.getItem('panel-values');"
               "if(saved)for(const pair of JSON.parse(saved))values.set(pair[0],pair[1]);}catch(e){}")

NAV_FILES = (
    "    if(next===page){arrive(anchor,motion());return;}\n"
    "    persist({anchor,transition:d,match:d.transition==='smart'?geometry():[]});\n"
    "    const url=(window.PAGE_URLS||{})[next];if(url)location.href=url+(anchor?'#'+encodeURIComponent(anchor):'');")

NAV_ROUTER = (
    "    if(next===page){arrive(anchor,motion());return;}\n"
    "    persist({anchor,transition:d,match:d.transition==='smart'?geometry():[]});\n"
    "    location.hash=next;")


def runtime(navigation='files', page_urls=None):
    """The interaction runtime with the navigation emission rule baked in.

    ``navigation='files'`` navigates between real page files through
    ``window.PAGE_URLS`` (also serving the ``routes`` template mode);
    ``navigation='router'`` switches hash-routed page components.
    """
    nav = NAV_ROUTER if navigation == 'router' else NAV_FILES
    code = (_RUNTIME.replace('ACTION_META', json.dumps({'momentary': MOMENTARY}))
                   .replace('ITEM_SCOPED_META', json.dumps(sorted(ITEM_SCOPED_ACTIONS)))
                   .replace('VALUES_INIT', VALUES_INIT)
                   .replace('NAV_IMPL', nav))
    if page_urls:
        code = f'window.PAGE_URLS={json.dumps(page_urls, separators=(",", ":"))};\n' + code
    return code


RUNTIME = runtime()
