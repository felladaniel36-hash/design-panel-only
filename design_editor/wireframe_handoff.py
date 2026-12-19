"""Developer handoff metadata, browser profiles, and standalone specification export."""
import html
import json
from .prototype_actions import web_url
from .twins import reconcile_twin

DEFAULTS = {
    'navigation':dict(active=False,scroll=0,scrolled='shadow'),
    'breadcrumb':dict(lines=1,truncate='clamp'), 'pagination':dict(direction='next',current=1,total=1),
    'field':dict(fieldType='text',placeholder='',initial='',fieldState='editable',required=False,mask='none',limit=0,counter=False,error='Check this field.'),
    'form':dict(validation='submit',submission='success',delay=650,message='',confirmation=''), 'submit':{},
    'content':dict(lines=0,contentState='ready',message='No results found.',reset=False),
    'media':dict(url='',alt='',ratio='16:9',fit='cover',message='Image unavailable'),
    'grid':dict(desktop=4,tablet=2,mobile=1,gap=20,min=0,max=1280),
    'modal':dict(dismissBackdrop=True,dismissEscape=True,lock=True,inside=True,dim=50),
    'toast':dict(message='Done.',placement='top-right',duration=4000,manual=True,stack=True),
    'accordion':dict(multiple=False,first=True), 'tabs':dict(fade=False),
}
ENUM = dict(truncate='clamp middle wrap',scrolled='shadow compact both',direction='first previous next last',fieldType='text email tel url number textarea',
            fieldState='editable read-only disabled error success',mask='none phone currency',validation='blur submit',
            submission='success redirect failure',contentState='ready empty skeleton spinner',fit='cover contain',
            placement='top-right bottom-center top-center')
LIMIT = dict(order=(0,999),lines=(0,12),scroll=(0,4000),current=(1,9999),total=(1,9999),
             limit=(0,10000),delay=(0,10000),desktop=(1,12),tablet=(1,12),mobile=(1,12),gap=(0,96),
             min=(0,1440),max=(0,1920),dim=(0,90),duration=(0,60000))


def spec(obj):
    raw=reconcile_twin(obj.get('handoff'),obj.get('handoffJson'),'handoffJson')
    profile=raw.get('profile')
    if not isinstance(profile,str) or profile not in DEFAULTS:profile=''
    out={'profile':profile} if profile else {}
    for key,default in dict(DEFAULTS.get(profile,{}),main=False,order=0,notes='').items():
        value=raw.get(key,default)
        if isinstance(default,bool):value=value if isinstance(value,bool) else default
        elif isinstance(default,int):
            try:value=max(LIMIT[key][0],min(LIMIT[key][1],int(value)))
            except (TypeError,ValueError,OverflowError):value=default
        else:
            value=value.strip()[:1800] if isinstance(value,str) else default
            if key in ENUM and value not in ENUM[key].split():value=default
            if key=='ratio' and value not in ('16:9','1:1','4:3','3:2','original box'):value=default
            if key=='url':value=web_url(value)
        if profile or value!=default:out[key]=value
    return out


def attrs(obj):
    data=spec(obj)
    return ' data-handoff="'+html.escape(json.dumps(data,separators=(',',':')),quote=True)+'"' if data else ''


def field_markup(obj, page):
    d=spec(obj)
    if d.get('profile')!='field':return ''
    esc=lambda v:html.escape(str(v),quote=True)
    uid='wire-field-'+page+'-'+str(obj.get('uid',''))
    label=esc(obj.get('label') or obj.get('caption') or 'Input')
    options=f'id="{esc(uid)}" placeholder="{esc(d["placeholder"])}" aria-describedby="{esc(uid+"-message")} {esc(uid+"-count")}"'
    if d['required']:options+=' required'
    if d['limit'] and (d['fieldType']!='number' or d['mask']!='none'):options+=f' maxlength="{d["limit"]}"'
    if d['fieldState']=='read-only':options+=' readonly'
    if d['fieldState']=='disabled':options+=' disabled'
    if d['fieldState']=='error':options+=' aria-invalid="true"'
    if d['fieldType']=='textarea':control=f'<textarea {options}>{esc(d["initial"])}</textarea>'
    else:
        typ='text' if d['mask']!='none' else d['fieldType']
        mode={'phone':'tel','currency':'decimal'}.get(d['mask'],'')
        control=f'<input type="{typ}" {options} value="{esc(d["initial"])}"'+(f' inputmode="{mode}"' if mode else '')+'>'
    return f'<label for="{esc(uid)}">{label}</label>{control}<small id="{esc(uid+"-message")}" class="wire-field-message" aria-live="polite"></small><small id="{esc(uid+"-count")}" class="wire-counter"></small>'


def report(title,pages):
    e=lambda v:html.escape(str(v),quote=True)
    blocks=[]
    for page in pages:
        rows=[]
        for obj in page.get('nodes',[]):
            d=spec(obj); trigger=reconcile_twin(obj.get('event'),obj.get('eventJson'),'eventJson'); beha=reconcile_twin(obj.get('behaviour'),obj.get('behaviourJson'),'behaviourJson')
            if not (d or trigger or any(v not in ('default','parent',False,0) for v in beha.values())):continue
            props={k:v for k,v in d.items() if k not in ('notes','profile') and v not in ('',None)}
            a=lambda values: '<br>'.join(f'<b>{e(k)}</b>: {e(v)}' for k,v in values.items() if v not in ('',None))
            rows.append(f'<tr><th scope="row">{e(obj.get("label") or obj.get("caption") or obj.get("kind"))}<small>{e(obj.get("uid",""))}</small></th>'
                        f'<td>{e(d.get("profile","General"))}<br>{a(props)}</td><td>{a(beha)}</td><td>{a(trigger)}</td><td>{e(d.get("notes",""))}</td></tr>')
        blocks.append(f'<section><h2>{e(page.get("name","Page"))}</h2><p>Page ID: {e(page.get("id",""))} · Viewport: {e(page.get("width") or "project default")} · Authored height: {e(page.get("height") or "default")}</p>'
                      +('<table><thead><tr><th>Item / ID</th><th>Handoff profile</th><th>Element behaviour</th><th>Interaction / target</th><th>Notes</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>' if rows else '<p>No item-specific rules recorded.</p>')+'</section>')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} — Developer handoff</title><style>
body{{margin:0 auto;max-width:1200px;padding:24px;font:15px/1.55 system-ui;color:#172538}}header{{border-bottom:3px solid #264870}}
table{{width:100%;border-collapse:collapse;table-layout:fixed}}td,th{{padding:10px;vertical-align:top;text-align:left;border:1px solid #d5dde5;overflow-wrap:anywhere;white-space:pre-wrap}}
thead{{background:#edf3fa}}small{{display:block;color:#506278}}h2{{margin-top:32px}}@media print{{body{{padding:0}}tr{{break-inside:avoid}}}}
</style><main><header><h1>{e(title)} — Developer handoff</h1><p>Reference viewports: desktop 1440 px · tablet 768 px · phone 375/390 px.</p></header>
<p>Check keyboard navigation, reduced motion, long or missing data and narrow screens. Submission outcomes are prototype simulations; document production API and validation contracts in Notes.</p>{''.join(blocks)}</main></html>'''

CSS='''
.wire-skip {position:fixed;z-index:3000;left:12px;top:10px;padding:10px 14px;background:#172538;color:white;transform:translateY(-200%)}
.wire-skip:focus {transform:none}
.wire-current {text-decoration:underline!important;text-underline-offset:.3em;font-weight:700!important}
.wire-shadow {box-shadow:0 6px 16px #0003!important}.wire-compact {scale:1 .82;transform-origin:top center!important}
.wire-field {overflow:visible!important;text-align:left!important;color:var(--ink,#172538);font:inherit}
.wire-field label,.wire-field small {display:block}.wire-field :is(input,textarea) {display:block;width:100%;min-height:2em;padding:.35em .5em;border:1px solid #748399;border-radius:4px;background:white;color:#172538;font:inherit}
.wire-field :is(input,textarea):focus-visible {outline:2px solid #2684ff;outline-offset:2px}
.wire-field :is(input,textarea):read-only:not(:disabled){background:#f0f3f6}
.wire-field :is(input,textarea):disabled{background:#e9edf3;opacity:.72;cursor:not-allowed}
.wire-field [data-field-state=success]{border-color:#178049}
.wire-field [aria-invalid=true] {border-color:#bd202e}.wire-field-message {color:#a21924}.wire-field-message[data-valid=true]{color:#147543}.wire-counter{text-align:right;color:#536176}
.wire-form-result {position:absolute;inset:auto 0 0;z-index:3;padding:6px 10px;background:#e9f7ee;color:#145c39}.wire-form-result[data-fail=true]{background:#feeceb;color:#8b1424}
.wire-spinner::before {content:"";display:inline-block;width:1em;height:1em;margin-inline-end:.45em;vertical-align:middle;border:.15em solid currentColor;border-inline-end-color:transparent;border-radius:50%;animation:wire-spin .85s linear infinite}
@keyframes wire-spin {to{rotate:360deg}}.wire-skeleton {width:100%;height:100%;min-height:22px;background:linear-gradient(90deg,#e0e4ea,#f2f4f7,#e0e4ea);border-radius:6px;animation:wire-pulse 1.2s alternate infinite}@keyframes wire-pulse {to{opacity:.5}}
.wire-media {display:grid;place-items:center;overflow:hidden;background:#e6ebf1;color:#33465c}.wire-media img {display:block;width:100%;height:100%}
.wire-clamp {display:-webkit-box!important;-webkit-box-orient:vertical;-webkit-line-clamp:var(--wire-lines);overflow:hidden!important;white-space:normal!important;overflow-wrap:anywhere}
.wire-grid {display:grid!important;align-content:start;gap:var(--wire-gap);grid-template-columns:repeat(var(--wire-cols),minmax(0,1fr));overflow:auto}
.wire-grid > .wire-grid-item, .wire-section-body > .object {position:relative!important;inset:auto!important;width:100%!important;height:auto!important;min-height:var(--wire-item-h,35px)!important}
.wire-panel-list {overflow:auto}.wire-accordion-btn,.wire-tab {display:inline-block;padding:.5em .7em;border:1px solid #a8b5c5;background:#edf2f7;color:#172538;cursor:pointer}
.wire-accordion-btn {display:block;width:100%;text-align:left}.wire-tab[aria-selected=true],.wire-accordion-btn[aria-expanded=true]{background:#cedef2;font-weight:700}
.wire-section-body {position:relative}.wire-section-body[hidden]{display:none!important}
.wire-backdrop {position:fixed;inset:0;z-index:499;background:#0008}.canvas-page .wire-backdrop {position:absolute;inset:auto 0 auto 0}
.wire-notices {position:fixed;display:flex;flex-direction:column;gap:8px;max-width:min(420px,calc(100% - 24px));z-index:3001;pointer-events:none}
.wire-notices[data-place=top-right]{top:12px;right:12px}.wire-notices[data-place=top-center]{top:12px;left:50%;translate:-50% 0}.wire-notices[data-place=bottom-center]{bottom:12px;left:50%;translate:-50% 0}
.wire-notice {pointer-events:auto;display:flex;align-items:center;gap:14px;padding:10px 14px;border-radius:5px;background:#18283b;color:white;box-shadow:0 4px 16px #0004}.wire-notice button{margin-inline-start:auto}
@media(prefers-reduced-motion:reduce){.wire-spinner::before,.wire-skeleton{animation:none}}
'''

RUNTIME=r'''
(() => {
  const page=document.querySelector('.canvas-page,.page');if(!page)return;
  const canvas=page.matches('.canvas-page');
  const all=[...page.querySelectorAll('[data-anchor-id]')];
  const byID=new Map(all.map(el=>[el.dataset.anchorId,el]));
  const cfg=new Map(all.filter(e=>e.hasAttribute('data-handoff')).map(e=>[e,JSON.parse(e.dataset.handoff)]));
  const box=el=>el.dataset.designBox?.split(',').map(Number);
  const descendants=el=>all.filter(n=>chain(n).includes(el));
  function chain(el){const found=[];for(let p=byID.get(el.dataset.parentId);p&&p!==el&&!found.includes(p);p=byID.get(p.dataset.parentId))found.push(p);return found;}
  const children=el=>all.filter(n=>n.dataset.parentId===el.dataset.anchorId);
  const node=(tag,text,cls)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text)e.textContent=text;return e;};
  const reduced=()=>matchMedia('(prefers-reduced-motion:reduce)').matches;
  function setNotice(el,action){
    const d=cfg.get(el)||{}, place=d.placement||'top-right', selector=`.wire-notices[data-place="${place}"]`;
    let stack=document.querySelector(selector);
    if(!stack){stack=node('div','','wire-notices');stack.dataset.place=place;stack.setAttribute('aria-label','Notifications');document.body.append(stack);}
    if(d.stack===false)stack.replaceChildren();
    const toast=node('div','','wire-notice');toast.setAttribute('role','status');toast.append(node('span',d.message||el.dataset.label||'Done.'));
    if(d.manual!==false){const close=node('button','×');close.type='button';close.setAttribute('aria-label','Dismiss notification');close.onclick=()=>toast.remove();toast.append(close);}
    stack.append(toast);if(!reduced()&&action?.transition!=='instant')toast.animate([{opacity:0,translate:'0 -8px'},{opacity:1,translate:'0 0'}],{duration:Math.min(500,action?.duration||180)});
    if((d.duration??4000)>0)setTimeout(()=>toast.remove(),d.duration??4000);
  }
  const opened=[];let priorOverflow=null;
  const activeModal=()=>opened.at(-1);
  const tabbables=group=>Array.from(new Set(group.flatMap(el=>[el,...el.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')]))).filter(el=>el.tabIndex>=0&&!el.disabled&&el.getClientRects().length);
  function snapBackdrop(m){if(!canvas)return;const r=page.getBoundingClientRect(),s=r.width/page.offsetWidth||1;
    m.backdrop.style.top=-r.top/s+'px';m.backdrop.style.height=document.documentElement.clientHeight/s+'px';}
  function openModal(target,group,close){
    const d=cfg.get(target);if(d?.profile!=='modal')return;
    const backdrop=node('div','','wire-backdrop');backdrop.setAttribute('aria-hidden','true');backdrop.style.background=`rgba(0,0,0,${d.dim/100})`;
    const focus=document.activeElement, oldRole=target.getAttribute('role'), oldLabel=target.getAttribute('aria-label');
    target.setAttribute('role','dialog');target.setAttribute('aria-modal','true');if(!oldLabel)target.setAttribute('aria-label',target.dataset.label||'Dialog');
    if(d.inside)target.style.overflowY='auto';
    if(!canvas)group.forEach(e=>{if(getComputedStyle(e).position==='static')e.style.position='relative';});
    (canvas?page:document.body).append(backdrop);
    const stacking=group.map(e=>[e,e.style.getPropertyValue('z-index'),e.style.getPropertyPriority('z-index')]);
    backdrop.style.zIndex=499+opened.length*2;
    for(const e of group)e.style.setProperty('z-index',String(500+opened.length*2),'important');
    const m={target,group,backdrop,focus,oldRole,oldLabel,d,stacking};opened.push(m);snapBackdrop(m);
    if(d.dismissBackdrop)backdrop.addEventListener('click',close);
    if(d.lock&&priorOverflow===null){priorOverflow=document.body.style.overflow;document.body.style.overflow='hidden';}
    target.tabIndex=-1;requestAnimationFrame(()=>{if(activeModal()===m)(tabbables(group)[0]||target).focus({preventScroll:true});});
  }
  function closeModal(target){
    const i=opened.findIndex(m=>m.target===target);if(i<0)return;
    const [m]=opened.splice(i,1);m.backdrop.remove();m.target.removeAttribute('aria-modal');
    for(const [el,z,priority] of m.stacking){if(z)el.style.setProperty('z-index',z,priority);else el.style.removeProperty('z-index');}
    if(m.oldRole===null)m.target.removeAttribute('role');else m.target.setAttribute('role',m.oldRole);
    if(m.oldLabel===null)m.target.removeAttribute('aria-label');
    if(!opened.some(item=>item.d.lock)&&priorOverflow!==null){document.body.style.overflow=priorOverflow;priorOverflow=null;}
    if(m.focus instanceof HTMLElement&&m.focus.getClientRects().length)m.focus.focus({preventScroll:true});
  }
  window.wireframeHandoff={toast:setNotice,openModal,closeModal,canEscape:()=>activeModal()?.d.dismissEscape!==false};
  document.addEventListener('keydown',e=>{
    const m=activeModal();if(!m||e.key!=='Tab')return;
    const order=tabbables(m.group);if(!order.length){e.preventDefault();m.target.focus();return;}
    const i=order.indexOf(document.activeElement);
    if(i<0||(e.shiftKey?i===0:i===order.length-1)){e.preventDefault();order[e.shiftKey?order.length-1:0].focus();}
  },true);
  window.addEventListener('scroll',()=>{for(const m of opened)snapBackdrop(m);},{passive:true});
  window.addEventListener('resize',()=>{for(const m of opened)snapBackdrop(m);});
  function clip(el,lines){
    if(lines){el.style.setProperty('--wire-lines',lines);el.classList.add('wire-clamp');}
    else el.style.whiteSpace='normal';
  }
  function disabled(el){
    if(window.panelElementState)window.panelElementState.set(el,'disabled');
    else{el.setAttribute('aria-disabled','true');el.tabIndex=-1;if(el instanceof HTMLButtonElement)el.disabled=true;}
  }
  const inputs=new Map(), forms=new Map(), submits=new Map(), scrolled=[];
  const grid=[];
  function relativeItem(e){e.style.setProperty('--wire-item-h',(box(e)?.[3]||e.offsetHeight||35)+'px');e.classList.add('wire-grid-item');}
  function nest(frame, child){
    const f=box(frame), c=box(child);if(!canvas||!f||!c)return;
    frame.append(child);child.style.left=c[0]-f[0]+'px';child.style.top=c[1]-f[1]+'px';
  }
  function carouselPanels(el,d){
    const kids=children(el).filter(k=>!k.dataset.handoff||cfg.get(k)?.profile!=='submit');
    if(!kids.length)return;
    el.classList.add('wire-panel-list');const isTab=d.profile==='tabs', header=node('div');
    if(isTab){header.setAttribute('role','tablist');el.append(header);}
    const list=[];
    function select(which,focus){
      for(const [i,{btn,body}] of list.entries()){
        const visible=which===i;btn.setAttribute('aria-selected',String(visible));btn.tabIndex=visible?0:-1;body.hidden=!visible;
        if(visible){if(focus)btn.focus();if(d.fade&&!reduced())body.animate([{opacity:0},{opacity:1}],150);}
      }
    }
    for(const [i,child] of kids.entries()){
      relativeItem(child);const body=node('div','','wire-section-body'),btn=node('button',child.dataset.label||'Section '+(i+1),isTab?'wire-tab':'wire-accordion-btn');
      btn.type='button';body.append(child);const base='wire-panel-'+el.dataset.anchorId.replace(/[^\w-]/g,'-')+'-'+i;
      body.id=base;btn.id=base+'-button';btn.setAttribute('aria-controls',base);body.setAttribute('aria-labelledby',btn.id);
      list.push({btn,body});
      if(isTab){btn.setAttribute('role','tab');body.setAttribute('role','tabpanel');header.append(btn);el.append(body);btn.onclick=()=>select(i,false);
        btn.onkeydown=e=>{const n={ArrowLeft:(i+list.length-1)%list.length,ArrowRight:(i+1)%list.length,Home:0,End:list.length-1}[e.key];if(n!==undefined){e.preventDefault();select(n,true);}};
      } else {
        const first=i===0&&d.first;body.hidden=!first;btn.setAttribute('aria-expanded',String(first));el.append(btn,body);
        btn.onclick=()=>{const on=body.hidden;if(on&&!d.multiple)for(const r of list){r.body.hidden=true;r.btn.setAttribute('aria-expanded','false');}
          body.hidden=!on;btn.setAttribute('aria-expanded',String(on));};
      }
    }
    if(isTab)select(0,false);
  }
  for(const [el,d] of cfg){
    if(d.order)el.tabIndex=d.order+1;
    if(d.profile==='navigation'){
      if(d.active){el.setAttribute('aria-current','page');el.classList.add('wire-current');}
      if(d.scroll)scrolled.push([el,d]);
    }
    if(d.profile==='breadcrumb'){
      if(d.truncate==='middle'){
        const full=el.textContent, parts=full.split(/\s*[›»/]\s*/).filter(Boolean);
        if(parts.length>2&&!el.children.length){el.textContent=parts[0]+' › … › '+parts.at(-1);el.title=full;el.setAttribute('aria-label',full);}
        clip(el,1);
      }else clip(el,d.truncate==='wrap'?0:d.lines);
    }
    if(d.profile==='pagination'){
      if(d.current<=1&&['first','previous'].includes(d.direction)||d.current>=d.total&&['next','last'].includes(d.direction))disabled(el);
    }
    if(d.profile==='field'){
      el.classList.add('wire-field');const input=el.querySelector('input,textarea');if(!input)continue;
      if(d.order){input.tabIndex=d.order+1;el.removeAttribute('tabindex');}inputs.set(el,{input,d});
    }
    if(d.profile==='form'){
      if(getComputedStyle(el).position==='static')el.style.position='relative';
      const output=node('div','','wire-form-result');output.hidden=true;output.setAttribute('role','status');el.append(output);forms.set(el,{d,output,busy:false});
    }
    if(d.profile==='submit')submits.set(el,d);
    if(d.profile==='content'){
      if(d.contentState==='ready')clip(el,d.lines);
      else {
        const existing=[...el.childNodes];const hidden=descendants(el);
        hidden.forEach(e=>e.classList.add('prototype-hidden'));
        if(d.contentState==='empty'){
          el.replaceChildren(node('div',d.message||'No results found.'));
          if(d.reset){const b=node('button','Reset');b.type='button';b.onclick=()=>{el.replaceChildren(...existing);hidden.forEach(e=>e.classList.remove('prototype-hidden'));clip(el,d.lines);};el.append(b);}
        }else if(d.contentState==='skeleton'){
          const p=node('div','','wire-skeleton');p.setAttribute('role','status');p.setAttribute('aria-label','Loading content');el.replaceChildren(p);el.setAttribute('aria-busy','true');
        }else{const p=node('div','Loading…','wire-spinner');p.setAttribute('role','status');el.replaceChildren(p);el.setAttribute('aria-busy','true');}
      }
    }
    if(d.profile==='media'){
      el.classList.add('wire-media');
      if(d.ratio!=='original box'){el.style.aspectRatio=d.ratio.replace(':',' / ');el.style.height='auto';}
      const img=node('img'), fallback=node('span',d.message||'Image unavailable');img.alt=d.alt;img.style.objectFit=d.fit;
      if(d.url){img.addEventListener('error',()=>el.replaceChildren(fallback),{once:true});el.replaceChildren(img);img.src=d.url;}
      else el.replaceChildren(fallback);
    }
    if(d.profile==='grid'){
      el.classList.add('wire-grid');el.style.setProperty('--wire-gap',d.gap+'px');grid.push([el,d]);
      for(const child of children(el)){
        el.append(child);relativeItem(child);
        for(const desc of descendants(child))if(!child.contains(desc))nest(child,desc);
      }
    }
    if(d.profile==='toast')el.classList.add('prototype-hidden');
    if(d.profile==='modal'&&d.inside&&canvas){for(const c of descendants(el))if(!el.contains(c))nest(el,c);}
    if(d.profile==='accordion'||d.profile==='tabs')carouselPanels(el,d);
  }
  function updateGrid(){
    const vw=document.documentElement.clientWidth;
    for(const [el,d] of grid){
      const base=vw<600?d.mobile:vw<1024?d.tablet:d.desktop;
      const ratio=canvas?page.getBoundingClientRect().width/page.offsetWidth||1:1;
      if(d.max){
        // Center a narrowed grid within its authored frame.
        const r=box(el), used=r?Math.min(r[2],d.max/ratio):d.max/ratio;
        el.style.maxWidth=used+'px';
        if(canvas&&r){const p=byID.get(el.dataset.parentId);const relative=p&&p.contains(el)&&box(p)?box(p)[0]:0;el.style.left=(r[0]-relative+(r[2]-used)/2)+'px';}
        else el.style.marginInline='auto';
      }
      let n=base;
      if(d.min)n=Math.min(base,Math.max(1,Math.floor((el.getBoundingClientRect().width+d.gap*ratio)/(d.min+d.gap*ratio))));
      el.style.setProperty('--wire-cols',n);
    }
  }
  updateGrid();window.addEventListener('resize',updateGrid);
  if(window.ResizeObserver)new ResizeObserver(updateGrid).observe(page.parentElement);
  const updateChrome=()=>{for(const [el,d] of scrolled){const on=window.scrollY>=d.scroll;el.classList.toggle('wire-shadow',on&&d.scrolled!=='compact');el.classList.toggle('wire-compact',on&&d.scrolled!=='shadow');}};
  updateChrome();window.addEventListener('scroll',updateChrome,{passive:true});
  const explicitMain=[...cfg].find(([el,d])=>d.main)?.[0]||page.querySelector('#main-content,[data-main-content]');
  if(explicitMain){
    const skip=node('a','Skip to main content','wire-skip');skip.href='#wire-main';skip.tabIndex=1;
    skip.onclick=e=>{e.preventDefault();explicitMain.tabIndex=-1;explicitMain.focus({preventScroll:true});explicitMain.scrollIntoView({block:'start'});};
    document.body.prepend(skip);
  }
  const belonging=(el,map)=>chain(el).find(p=>map.has(p))||el.closest('[data-handoff]')?.parentElement?.closest('[data-handoff]');
  function fieldStatus(el,entry,validate){
    const {input,d}=entry, message=el.querySelector('.wire-field-message'),count=el.querySelector('.wire-counter');
    count.textContent=d.counter?`${input.value.length}${d.limit?' / '+d.limit:''}`:'';
    if(!validate){input.dataset.fieldState=input.disabled?'disabled':input.readOnly?'read-only':
      input.getAttribute('aria-invalid')==='true'?'error':input.value?'filled':'empty';return true;}
    if(input.disabled||input.readOnly)return true;
    let ok=input.validity.valid;
    if(input.value&&d.mask==='phone')ok=ok&&input.value.replace(/\D/g,'').length===10;
    if(input.value&&d.mask==='currency')ok=ok&&/^\d+(\.\d{1,2})?$/.test(input.value);
    input.setAttribute('aria-invalid',String(!ok));input.dataset.fieldState=ok?(input.value?'success':'empty'):'error';message.dataset.valid=String(ok);
    message.textContent=ok?(input.value?'Valid':''):(d.error||input.validationMessage||'Check this field.');return ok;
  }
  for(const [el,entry] of inputs){
    const {input,d}=entry;fieldStatus(el,entry,false);
    const message=el.querySelector('.wire-field-message');
    if(d.fieldState==='error')message.textContent=d.error;
    if(d.fieldState==='success'){input.dataset.fieldState='success';message.dataset.valid='true';message.textContent='Valid';}
    input.addEventListener('input',()=>{
      if(d.mask==='phone'){const n=input.value.replace(/\D/g,'').slice(0,10);input.value=n.length>6?`(${n.slice(0,3)}) ${n.slice(3,6)}-${n.slice(6)}`:n.length>3?`(${n.slice(0,3)}) ${n.slice(3)}`:n;}
      if(d.mask==='currency'){const [head,...tail]=input.value.replace(/[^\d.]/g,'').split('.');input.value=head+(tail.length?'.'+tail.join('').slice(0,2):'');}
      fieldStatus(el,entry,false);
    });
    input.addEventListener('blur',()=>{const form=belonging(el,forms);if(forms.get(form)?.d.validation==='blur')fieldStatus(el,entry,true);});
    input.addEventListener('keydown',e=>{const form=belonging(el,forms);if(form&&e.key==='Enter'&&input.tagName!=='TEXTAREA'){e.preventDefault();runForm(form);}});
  }
  function runForm(form){
    const f=forms.get(form);if(!f||f.busy)return;
    const fields=[...inputs].filter(([el])=>belonging(el,forms)===form);
    const invalid=fields.filter(([el,entry])=>!fieldStatus(el,entry,true));
    if(invalid.length){invalid[0][1].input.focus();return;}
    const controls=[...submits.keys()].filter(el=>belonging(el,forms)===form), old=controls.map(el=>[el,el.disabled,el.getAttribute('aria-disabled')]);
    f.busy=true;form.setAttribute('aria-busy','true');f.output.hidden=false;f.output.classList.add('wire-spinner');f.output.dataset.fail='false';f.output.textContent='Submitting…';
    for(const el of controls){el.setAttribute('aria-disabled','true');if(el instanceof HTMLButtonElement)el.disabled=true;}
    setTimeout(()=>{
      f.busy=false;form.removeAttribute('aria-busy');f.output.classList.remove('wire-spinner');
      for(const [el,was,aria] of old){if(el instanceof HTMLButtonElement)el.disabled=was;if(aria===null)el.removeAttribute('aria-disabled');else el.setAttribute('aria-disabled',aria);}
      const fail=f.d.submission==='failure';f.output.dataset.fail=String(fail);f.output.setAttribute('role',fail?'alert':'status');
      f.output.textContent=f.d.message||(fail?'Network error. Please try again.':'Submitted successfully.');
      if(f.d.submission==='redirect'&&f.d.confirmation)window.dispatchEvent(new CustomEvent('wireframe-navigate',{detail:f.d.confirmation}));
    },f.d.delay);
  }
  document.addEventListener('click',e=>{
    const el=e.target instanceof Element?e.target.closest('[data-handoff]'):null;
    if(el?.getAttribute('aria-disabled')==='true'||el?.disabled){e.preventDefault();e.stopImmediatePropagation();return;}
    if(!submits.has(el))return;const form=belonging(el,forms);if(form){e.preventDefault();e.stopImmediatePropagation();runForm(form);}
  },true);
  for(const form of forms.keys())if(form instanceof HTMLFormElement)form.addEventListener('submit',e=>{e.preventDefault();runForm(form);});
})();
'''
