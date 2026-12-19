from .render_node import RenderState, emit_node, subnav_slug
from . import prototype_actions as proto
from . import element_behaviour as behaviour
from . import wireframe_handoff as wire
from . import content_hash
from . import node_defaults
from .google_assets import font_variant, font_css_url
import html
import json
from pathlib import Path










def _script_json(value):
    return json.dumps(value,ensure_ascii=True).replace('<',r'\u003c')


def render_single(title, design):
    """Render a design's first (or only) page as one standalone document.

    The per-page renderer shared by the stack exporter; also used by tests and
    smokes that need the markup of a single page.
    """
    pages = design.get('pages') or []
    if pages:
        page = pages[0]
    else:
        page = {'id': 'page-1', 'name': 'Page 1',
                'nodes': design.get('items') or [], 'height': design.get('height') or 0}
    return page_document(title, design, page)


def page_document(title, design, page, navigation='files', page_urls=None):
    """Render one saved page to a complete standalone HTML document."""
    return _render_page(title, dict(design,
        items=page.get('nodes') or [], height=page.get('height') or 0,
        viewport=page.get('width') or design.get('viewport') or 0, pageId=page.get('id', 'page-1')),
        navigation=navigation, page_urls=page_urls)


def render_selection_preview(title, design, page, nodes=None):
    """Preview one page (or a subset of its nodes) through the export renderer.

    This is deliberately the same :func:`page_document` path as a full export —
    there is no second renderer to drift out of sync. ``nodes`` restricts the
    render to the current selection (sections/groups are kept so nesting and
    layout math stay correct).
    """
    selected = None
    if nodes is not None:
        keep = {n.get('uid') for n in nodes if isinstance(n, dict)}
        page_nodes = [n for n in (page.get('nodes') or [])
                      if not isinstance(n, dict) or n.get('uid') in keep
                      or n.get('kind') in ('Design Section', 'Group')]
        selected = page_nodes
    return page_document(title, dict(design, items=list(selected or [])),
                         dict(page, nodes=selected if selected is not None
                              else page.get('nodes') or []))


def preview_summary(design, page, nodes=None):
    """A compact plain-text preview summary for the inspector dock.

    Derived from the same geometry/grid math the renderer uses, so what the
    dock reports is what the export will emit.
    """
    from . import design_ir
    source = nodes if nodes is not None else (page.get('nodes') or [])
    mobile = bool(design.get('mobile'))
    ref_width = 390 if mobile else 1440
    params = design_ir.grid_params(ref_width)
    page_w = float(page.get('width') or ref_width)
    page_h = float(page.get('height') or design.get('height') or (844 if mobile else 810))
    lines = [f"Page {page.get('name') or page.get('id') or 'page'} · "
             f"{int(page_w)}×{int(page_h)} px · {params['columns']} cols · "
             f"column {params['columnWidth']} px"]
    for node in source:
        if not isinstance(node, dict) or node.get('kind') in ('Design Section', 'Group'):
            continue
        box = design_ir.item_box(node, page_w, page_h, ref_width, params)
        lines.append(
            f"  {node.get('label') or node.get('caption') or node.get('uid') or 'item'}: "
            f"{box['w']:.0f}×{box['h']:.0f} at {box['x']:.0f},{box['y']:.0f} · "
            f"col {box['column']['start']}+{box['column']['span']}")
    return '\n'.join(lines)


# Static runtime snippets for the rendered page. Module-level so the render
# function stays focused on structure; the values are byte-identical literals.


# Static runtime snippets for the rendered page. They are module-level literals so
# _render_page stays focused on structure; the emitted text is unchanged.
CANVAS_SCRIPT = """<script>
(() => {
  if (window.CSS && CSS.supports('transform','scale(tan(atan2(1px, 1px)))') && CSS.supports('width','1cqw')) return;
  const viewport=document.querySelector('.canvas-fit'), canvas=viewport.firstElementChild;
  function fit() {
    canvas.style.setProperty('--canvas-scale',viewport.getBoundingClientRect().width/canvas.offsetWidth);
  }
  fit();
  if (window.ResizeObserver) new ResizeObserver(fit).observe(viewport);
  else window.addEventListener('resize',fit);
})();
</script>"""

CURVE_SCRIPT = """<script>
(() => {
  function fitCurves() {
    document.querySelectorAll('svg[data-curve]').forEach(svg => {
      const [left,right,base,leading,bend,align] = svg.dataset.curve.split(',').map(Number);
      svg.querySelectorAll('textPath').forEach((text,i) => {
        const path=document.getElementById(text.getAttribute('href').slice(1));
        const span=Math.max(1,text.getComputedTextLength());
        const x=left+Math.max(0,right-left-span)*align, y=base+i*leading;
        path.setAttribute('d', `M${x} ${y} Q${x+span/2} ${y+2*bend} ${x+span} ${y}`);
      });
    });
  }
  fitCurves();
  if(document.fonts)document.fonts.ready.then(fitCurves);
})();
</script>"""

DROPDOWN_SCRIPT = """<script>
    document.addEventListener('click', (event) => {
      for (const menu of document.querySelectorAll('.nav-disclosure[open]')) {
        if (!menu.contains(event.target) || event.target.closest('.dropdown-item,.mega-item')) menu.open = false;
      }
    });
    document.addEventListener('keydown', (event) => {
      const menu = event.target.closest('.nav-disclosure[open]');
      if (event.key === 'Escape' && menu) {
        event.preventDefault();
        menu.open = false;
        menu.querySelector('summary').focus();
      }
    });
    </script>"""

EDITORIAL_SCRIPT = """<script>
    for (const trigger of document.querySelectorAll('.editorial-trigger[aria-controls]')) {
      const menu = document.getElementById(trigger.getAttribute('aria-controls'));
      if (!menu) continue;
      trigger.addEventListener('click', () => {
        if (menu.open) return;
        menu.showModal();
        trigger.setAttribute('aria-expanded', 'true');
        document.documentElement.classList.add('editorial-menu-open');
      });
      menu.addEventListener('click', (event) => {
        if (event.target.closest('.editorial-close,.editorial-destination')) menu.close();
      });
      menu.addEventListener('close', () => {
        trigger.setAttribute('aria-expanded', 'false');
        if (!document.querySelector('.editorial-overlay[open]')) document.documentElement.classList.remove('editorial-menu-open');
        trigger.focus({preventScroll:true});
      });
    }
    </script>"""

COMMAND_SCRIPT = """<script>
    const commandOpeners = [];
    for (const header of document.querySelectorAll('.command-navbar')) {
      const trigger = header.querySelector('.command-trigger'), dialog = header.querySelector('.command-palette');
      if (!trigger || !dialog) continue;
      const input = dialog.querySelector('input');
      const entries = [...dialog.querySelectorAll('.command-results a,.command-results button')];
      trigger.setAttribute('aria-controls',dialog.id);
      trigger.querySelector('kbd').textContent = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Ctrl K';
      function filterCommands() {
        const query = input.value.trim().toLowerCase();
        entries.forEach(item => item.hidden = !item.textContent.toLowerCase().includes(query));
        dialog.querySelectorAll('section').forEach(section => section.hidden = !section.querySelector('a:not([hidden]),button:not([hidden])'));
        dialog.querySelector('.command-empty').hidden = entries.some(item => !item.hidden);
      }
      function openCommands() {
        if (!dialog.open && !document.querySelector('dialog[open]')) {
          input.value = ''; filterCommands(); dialog.showModal(); trigger.setAttribute('aria-expanded','true');
        }
        if (dialog.open) input.focus();
      }
      commandOpeners.push(openCommands);
      trigger.addEventListener('click',openCommands);
      input.addEventListener('input',filterCommands);
      dialog.addEventListener('close',() => { trigger.setAttribute('aria-expanded','false'); trigger.focus({preventScroll:true}); });
      dialog.addEventListener('keydown',event => {
        const shown = entries.filter(item => !item.hidden), index = shown.indexOf(document.activeElement);
        if (shown.length && ['ArrowDown','ArrowUp'].includes(event.key) && (event.target===input || index>=0)) {
          event.preventDefault();
          shown[index<0 ? (event.key==='ArrowDown' ? 0 : shown.length-1) : (index+(event.key==='ArrowDown'?1:-1)+shown.length)%shown.length].focus();
        } else if (event.key==='Enter' && event.target===input && shown.length) {
          event.preventDefault(); shown[0].click();
        }
      });
      entries.forEach(item => item.addEventListener('click',() => {
        if (item.dataset.command==='theme') { dialog.classList.toggle('command-dark'); input.focus(); }
        else dialog.close();
      }));
    }
    document.addEventListener('keydown', event => {
      if ((event.metaKey || event.ctrlKey) && !event.altKey && event.key.toLowerCase()==='k' && commandOpeners.length) {
        event.preventDefault(); commandOpeners[0]();
      }
    });
    </script>"""

WORKSPACE_SCRIPT = """<script>
    for (const bar of document.querySelectorAll('.workspace-topbar')) {
      const toggle=bar.querySelector('.workspace-toggle'), drawer=bar.querySelector('.workspace-drawer');
      if(toggle && drawer){
        toggle.setAttribute('aria-controls',drawer.id);
        toggle.addEventListener('click',()=>{ if(!drawer.open){drawer.showModal();toggle.setAttribute('aria-expanded','true');} });
        drawer.addEventListener('close',()=>{toggle.setAttribute('aria-expanded','false');toggle.focus();});
        drawer.querySelectorAll('a').forEach(link=>link.addEventListener('click',()=>drawer.close()));
      }
      const share=bar.querySelector('.workspace-share'), status=bar.querySelector('.workspace-status');
      share?.addEventListener('click',async()=>{
        try { await navigator.clipboard.writeText(location.href); status.textContent='Link copied'; }
        catch { status.textContent='Copy the page link from your address bar.'; }
        clearTimeout(bar.shareTimer); bar.shareTimer=setTimeout(()=>status.textContent='',3500);
      });
    }
    </script>"""

SUBNAV_SCRIPT = """<script>
    const stickyBars = [...document.querySelectorAll('.sticky-subnav')].map(bar => ({
      bar, links:[...bar.querySelectorAll('.sticky-tab')].map(link => ({link, target:document.getElementById(link.hash.slice(1))}))
    }));
    let stickyFrame=0;
    function updateStickyBars(){
      stickyFrame=0;
      const root=document.scrollingElement;
      const range=root.scrollHeight-root.clientHeight;
      const fraction=range>0 ? Math.max(0,Math.min(1,root.scrollTop/range)) : 0;
      for(const {bar,links} of stickyBars){
        bar.style.setProperty('--scroll-progress',fraction);
        const threshold=Math.max(0,bar.getBoundingClientRect().bottom)+12;
        const targets=links.filter(item=>item.target).map(item=>({...item,top:item.target.getBoundingClientRect().top})).sort((a,b)=>a.top-b.top);
        let active=targets[0]?.link ?? links[0]?.link;
        for(const item of targets) if(item.top<=threshold || fraction>=0.999) active=item.link;
        for(const {link} of links){
          if(link===active) link.setAttribute('aria-current','location'); else link.removeAttribute('aria-current');
        }
      }
    }
    function scheduleSticky(){ if(!stickyFrame) stickyFrame=requestAnimationFrame(updateStickyBars); }
    addEventListener('scroll',scheduleSticky,{passive:true});
    addEventListener('resize',scheduleSticky);
    addEventListener('load',scheduleSticky);
    if('ResizeObserver' in window) new ResizeObserver(scheduleSticky).observe(document.querySelector('.page'));
    updateStickyBars();
    </script>"""

MINI_SCRIPT = """<script>
    for (const rail of document.querySelectorAll('.mini-sidebar')) {
      const toggle=rail.querySelector('.mini-toggle'), nav=rail.querySelector('.mini-nav');
      if(!toggle || !nav) continue;
      toggle.setAttribute('aria-controls',nav.id);
      toggle.addEventListener('click',()=> {
        const collapsed=rail.classList.toggle('mini-collapsed');
        toggle.setAttribute('aria-expanded',String(!collapsed));
        toggle.setAttribute('aria-label',collapsed?'Expand sidebar':'Collapse sidebar');
      });
    }
    </script>"""

HOVER_SCRIPT = """<script>
    for (const rail of document.querySelectorAll('.hover-rail')) {
      const pin=rail.querySelector('.hover-pin');
      if (!pin) continue;
      pin.addEventListener('click',()=>{
        const pinned=rail.classList.toggle('hover-pinned');
        const name=pinned?'Unpin sidebar':'Pin sidebar open';
        pin.setAttribute('aria-pressed',String(pinned));
        pin.setAttribute('aria-label',name);
        pin.title=name;
        const label=pin.querySelector('.hover-label,.fold-label');
        if(label) label.textContent=pinned?'Unpin':pin.dataset.originalLabel;
      });
      pin.dataset.originalLabel=pin.querySelector('.hover-label,.fold-label')?.textContent||'Pin open';
    }
    </script>"""

DUAL_SCRIPT = """<script>
    const dualModules = {
      Messages:['Messages','DIRECT MESSAGES','Inbox','Mentions','Saved'],
      Analytics:['Analytics','REPORTS','Overview','Traffic','Conversions'],
      Settings:['Settings','WORKSPACE','Preferences','Members','Billing']
    };
    for(const shell of document.querySelectorAll('.dual-shell')){
      const panel=shell.querySelector('.dual-secondary'), heading=shell.querySelector('.dual-heading'), links=shell.querySelector('.dual-links');
      const collapse=shell.querySelector('.dual-toggle'), reopen=shell.querySelector('.dual-reopen');
      const buttons=[...shell.querySelectorAll('.dual-module')];
      if(!panel || !heading || !links || !collapse || !reopen) continue;
      const originalHeading=heading.textContent, originalLinks=[...links.childNodes].map(n=>n.cloneNode(true));
      [collapse,reopen,...buttons].forEach(button=>button.setAttribute('aria-controls',panel.id));
      function setCollapsed(state){
        shell.classList.toggle('dual-collapsed',state);panel.hidden=state;
        collapse.setAttribute('aria-expanded',String(!state));reopen.setAttribute('aria-expanded',String(!state));
      }
      collapse.addEventListener('click',()=>{setCollapsed(true);reopen.focus();});
      reopen.addEventListener('click',()=>{setCollapsed(false);collapse.focus();});
      buttons.forEach(button=>button.addEventListener('click',()=>{
        const name=button.getAttribute('aria-label');
        const data=Object.hasOwn(dualModules,name)?dualModules[name]:null;
        buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
        links.replaceChildren();
        if(!data){heading.textContent=originalHeading;links.append(...originalLinks.map(n=>n.cloneNode(true)));}
        else{
          heading.textContent=data[0];
          const group=document.createElement('h2');group.className='dual-group';group.textContent=data[1];links.append(group);
          for(const text of data.slice(2)){
            const a=document.createElement('a');a.className='dual-link';a.href='#'+text.toLowerCase().replaceAll(' ','-');a.textContent=text;links.append(a);
          }
        }
        setCollapsed(false);
      }));
    }
    </script>"""

DRILL_SCRIPT = """<script>
    for (const sidebar of document.querySelectorAll('.drill-sidebar')) {
      const track=sidebar.querySelector('.drill-track');
      const panels=[...track.querySelectorAll('[data-drill-panel]')];
      if(!panels.length) continue;
      const triggers=new Map();
      sidebar.addEventListener('click',event=>{
        const button=event.target.closest('[data-drill-target]');
        if(!button) return;
        const source=button.closest('[data-drill-panel]');
        const index=panels.findIndex(panel=>panel.dataset.drillPanel===button.dataset.drillTarget);
        if(index<0||!source) return;
        const target=panels[index], back=button.classList.contains('drill-back');
        if(!back) triggers.set(target,button);
        target.inert=false;target.removeAttribute('aria-hidden');
        track.style.transform=`translateX(-${index*100}%)`;
        target.scrollTop=0;
        (back && triggers.get(source) ? triggers.get(source) : target.querySelector('.drill-title'))?.focus({preventScroll:true});
        for(const panel of panels) if(panel!==target){panel.inert=true;panel.setAttribute('aria-hidden','true');}
      });
    }
    </script>"""

FACET_SCRIPT = """<script>
    for(const sidebar of document.querySelectorAll('.facet-sidebar')){
      const chips=sidebar.querySelector('.facet-chips'), status=sidebar.querySelector('.facet-status');
      const prices=[...sidebar.querySelectorAll('[data-price]')], brands=[...sidebar.querySelectorAll('[data-facet=brand]')];
      const colors=[...sidebar.querySelectorAll('[data-facet=color]')], stock=sidebar.querySelector('[data-facet=stock]');
      const range={min:0,max:500};
      function sync(){ prices.forEach(input=>input.value=range[input.dataset.price]); }
      function refresh(){
        const state={price:{...range},brands:brands.filter(x=>x.checked).map(x=>x.value),colors:colors.filter(x=>x.getAttribute('aria-pressed')==='true').map(x=>x.value),inStock:Boolean(stock?.checked)};
        chips.replaceChildren();
        function chip(text,remove){ const b=document.createElement('button');b.type='button';b.textContent=text+' ×';b.setAttribute('aria-label','Remove '+text);b.addEventListener('click',()=>{remove();sync();refresh();sidebar.querySelector('.facet-clear')?.focus();});chips.append(b); }
        if(range.min!==0 || range.max!==500) chip('$'+range.min+'–$'+range.max,()=>{range.min=0;range.max=500;});
        brands.filter(x=>x.checked).forEach(x=>chip(x.value,()=>x.checked=false));
        colors.filter(x=>x.getAttribute('aria-pressed')==='true').forEach(x=>chip(x.value,()=>x.setAttribute('aria-pressed','false')));
        if(stock?.checked) chip('In stock',()=>stock.checked=false);
        chips.hidden=!chips.childElementCount;
        status.textContent=chips.childElementCount ? chips.childElementCount+' active filter'+(chips.childElementCount===1?'':'s') : '';
        sidebar.dispatchEvent(new CustomEvent('filterschange',{bubbles:true,detail:state}));
      }
      prices.forEach(input=>input.addEventListener(input.type==='range'?'input':'change',()=>{
        const key=input.dataset.price, value=input.valueAsNumber;
        if(Number.isFinite(value)) range[key]=key==='min'?Math.max(0,Math.min(range.max,value)):Math.max(range.min,Math.min(500,value));
        sync();refresh();
      }));
      [...brands,stock].filter(Boolean).forEach(x=>x.addEventListener('change',refresh));
      colors.forEach(x=>x.addEventListener('click',()=>{x.setAttribute('aria-pressed',String(x.getAttribute('aria-pressed')!=='true'));refresh();}));
      sidebar.querySelector('.facet-clear')?.addEventListener('click',()=>{
        range.min=0;range.max=500;brands.forEach(x=>x.checked=false);colors.forEach(x=>x.setAttribute('aria-pressed','false'));if(stock)stock.checked=false;
        sync();refresh();
      });
    }
    </script>"""

TOC_SCRIPT = """<script>
    const tocDesktop=matchMedia('(min-width:1120px)');
    const tocRails=[...document.querySelectorAll('.toc-rail')];
    function resizeToc(){for(const rail of tocRails){const d=rail.querySelector('.toc-disclosure');if(d)d.open=tocDesktop.matches;}}
    resizeToc();tocDesktop.addEventListener('change',resizeToc);
    let tocFrame=0;
    function updateToc(){
      tocFrame=0;
      const root=document.scrollingElement;
      const nearEnd=root.scrollTop>0 && root.scrollTop+root.clientHeight>=root.scrollHeight-2;
      for(const rail of tocRails){
        const links=[...rail.querySelectorAll('.toc-links a')];
        const entries=links.map(link=>({link,target:document.getElementById(link.hash.slice(1))})).filter(item=>item.target);
        let active=entries[0]?.link;
        for(const item of entries) if(item.target.getBoundingClientRect().top<=Math.min(140,innerHeight*.25)||nearEnd) active=item.link;
        for(const link of links){if(link===active)link.setAttribute('aria-current','location');else link.removeAttribute('aria-current');}
      }
    }
    function scheduleToc(){if(!tocFrame)tocFrame=requestAnimationFrame(updateToc);}
    addEventListener('scroll',scheduleToc,{passive:true});addEventListener('resize',scheduleToc);addEventListener('load',scheduleToc);
    if('ResizeObserver' in window)new ResizeObserver(scheduleToc).observe(document.querySelector('.page'));
    for(const link of document.querySelectorAll('.toc-links a'))link.addEventListener('click',()=>{if(!tocDesktop.matches&&document.getElementById(link.hash.slice(1)))link.closest('.toc-disclosure').open=false;});
    updateToc();
    </script>"""

OFFCANVAS_SCRIPT = """<script>
    for(const shell of document.querySelectorAll('.offcanvas-shell')){
      const trigger=shell.querySelector('.offcanvas-trigger'), drawer=shell.querySelector('.offcanvas-drawer');
      if(!trigger || !drawer) continue;
      trigger.setAttribute('aria-controls',drawer.id);
      trigger.addEventListener('click',()=>{
        if(drawer.open) return;
        drawer.showModal();trigger.setAttribute('aria-expanded','true');
      });
      const outside=event=>{
        const r=drawer.getBoundingClientRect();
        return event.target===drawer && (event.clientX<r.left||event.clientX>=r.right||event.clientY<r.top||event.clientY>=r.bottom);
      };
      let startedOutside=false;
      drawer.addEventListener('pointerdown',event=>{startedOutside=outside(event);});
      drawer.addEventListener('pointercancel',()=>{startedOutside=false;});
      drawer.addEventListener('click',event=>{
        if(event.target.closest('.offcanvas-close,.offcanvas-links a') || (startedOutside && outside(event))) drawer.close();
        startedOutside=false;
      });
      drawer.addEventListener('close',()=>{trigger.setAttribute('aria-expanded','false');trigger.focus({preventScroll:true});});
    }
    </script>"""

KIT_SCRIPT = """<script>
    document.querySelectorAll('button.kit-toggle').forEach(button=>button.addEventListener('click',()=>{
      button.setAttribute('aria-pressed',String(button.getAttribute('aria-pressed')!=='true'));
    }));
    </script>"""


def _licence_notices(items):
    """Licence comment blocks for the third-party icon sets a page uses."""
    notice = ''
    if any(o.get('assetProvider')=='google-material' or o.get('uiType') in ('dual-primary','trigger-bar','workspace-topbar','crumb-folder') for o in items):
        license_text=Path(__file__).with_name('assets').joinpath('MATERIAL-SYMBOLS-LICENSE.txt').read_text(encoding='utf-8')
        notice+='<!-- Google Material Symbols, Apache 2.0:\n'+license_text.replace('--','- -')+'\n-->\n'
    if any(o['kind']=='Icon' and not o.get('assetProvider') for o in items):
        license_text=Path(__file__).with_name('assets').joinpath('LUCIDE-LICENSE.txt').read_text(encoding='utf-8')
        notice+='<!-- Legacy SVG icon license:\n'+license_text.replace('--','- -')+'\n-->\n'
    return notice


def _font_links(items):
    """Google Fonts stylesheet links for the text runs on a page."""
    font_urls=set()
    for o in items:
        if o.get('kind')=='Text' and o.get('fontSource')=='google' and not o.get('hidden'):
            try:
                family=o['family'];weight,italic=font_variant(family,float(o.get('weight',400)),bool(o.get('italic')))
                font_urls.add(font_css_url(family,weight,italic))
            except (ValueError,KeyError):pass
    fonts=''.join('<link rel="stylesheet" href="'+html.escape(url,quote=True)+'">' for url in sorted(font_urls))
    return fonts


def _canvas_css(width, height):
    """Fixed-artboard CSS for exact (canvas) placement."""
    return f"""
.canvas-fit {{ position:relative; width:100%; max-width:{width}px; margin-inline:auto; aspect-ratio:{width}/{height}; overflow:hidden; container-type:inline-size; }}
.canvas-page {{ position:absolute; top:0; left:0; width:{width}px; height:{height}px; overflow:hidden; isolation:isolate; background:white; transform-origin:top left; transform:scale(var(--canvas-scale,1)); }}
@supports (transform:scale(tan(atan2(1px, 1px)))) and (width:1cqw) {{
  .canvas-page {{ --canvas-scale:tan(atan2(100cqw, {width}px)); }}
}}
.canvas-page > .canvas-item {{ position:absolute; display:block; margin:0; min-width:0; min-height:0; max-width:none; max-height:none; }}
.canvas-page > a.canvas-item {{ text-decoration:none; }}
[data-prototype] {{ cursor:pointer; }}
.canvas-page > button.canvas-item {{ appearance:none; cursor:pointer; }}
.canvas-page > .canvas-item :is(input,select,textarea) {{ width:100%; font:inherit; }}
"""


def _base_css(width, height, canvas_css, behaviour_css, responsive_css, handoff_css):
    """Document stylesheet: tokens, layout, controls and per-state rules."""
    return f''':root {{ --space-unit: 4px; --gutter: clamp(16px, 12px + 1.5vw, 32px); --container-max: 1280px; --section-gap: calc(2 * var(--space-unit)); }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 16px system-ui, sans-serif; }}
.page {{ position: relative; max-width: {width}px; margin-inline: auto; aspect-ratio: {width}/{height}; }}
.object {{ position: absolute; left: calc(var(--sx) * 100%); top: calc(var(--sy) * 100%); width: calc(var(--sw) * 100%); height: calc(var(--sh) * 100%); background: var(--fill); }}
.ellipse {{ border-radius: 50%; }}
.text {{ background: transparent; color: var(--ink); padding: var(--pad); overflow-wrap: anywhere; overflow: hidden; }}
 .text {{ margin:0; }}
.frame.split-navbar {{ display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); align-items:center; gap:12px; min-height:72px; height:auto; padding:0 32px; }}
.split-navbar > div {{ display:flex; align-items:center; gap:24px; min-width:0; }}
.split-navbar .nav-start {{ justify-self:start; }}
.split-navbar .nav-center {{ justify-self:center; }}
.split-navbar .nav-end {{ justify-self:end; }}
.split-navbar a {{ display:inline-flex; align-items:center; justify-content:center; min-height:44px; text-decoration:none; overflow-wrap:anywhere; }}
.split-navbar a:not(.nav-action):hover {{ text-decoration:underline; }}
.split-navbar a.nav-logo {{ letter-spacing:.06em; }}
.split-navbar a.nav-action {{ padding:0 14px; white-space:nowrap; }}
@media(max-width:680px) {{
  .frame.split-navbar {{ grid-template-columns:minmax(0,1fr) minmax(0,1fr); padding:8px 16px; gap:8px; }}
  .split-navbar .nav-center {{ grid-column:1/-1; grid-row:1; }}
  .split-navbar .nav-start,.split-navbar .nav-end {{ grid-row:2; flex-wrap:wrap; gap:8px; }}
}}
.with-lucide {{ display:inline-flex; align-items:center; gap:8px; }}
.template-lucide {{ display:inline-flex; flex:0 0 auto; width:var(--icon-width,20px); height:var(--icon-height,20px); align-items:center; justify-content:center; }}
.template-lucide svg {{ display:block; width:100%; height:100%; }}
.with-lucide:is(.drill-next,.tree-folder,.dropdown-trigger,.mega-trigger)::before,.with-lucide:is(.drill-next,.tree-folder,.dropdown-trigger,.mega-trigger)::after {{ content:none; }}
.tree-folder.with-lucide .template-lucide {{ order:-1; transform:rotate(-90deg); }}
.tree-sidebar details[open] > .tree-folder.with-lucide .template-lucide {{ transform:none; }}
.nav-disclosure[open] > .with-lucide .template-lucide {{ transform:rotate(180deg); }}
.mini-collapsed .fold-label {{ position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }}
@media(min-width:768px) {{
 .page > .hover-rail .fold-label {{ opacity:0; transition:opacity .15s ease; }}
 .page > .hover-rail:is(:focus-within,.hover-pinned) .fold-label {{ opacity:1; }}
}}
@media(min-width:768px) and (hover:hover) and (pointer:fine) {{ .page > .hover-rail:hover .fold-label {{ opacity:1; transition-delay:.12s; }} }}
.lucide-busy .template-lucide {{ animation:kit-spin .75s linear infinite; }}
@media(prefers-reduced-motion:reduce) {{ .lucide-busy .template-lucide {{ animation:none; }} }}
button.template-node.kit-button {{ display:inline-flex; align-items:center; justify-content:center; gap:8px; width:min(var(--kit-width),100%); height:auto; min-height:var(--kit-height); padding:0; border:1px solid transparent; line-height:1.2; overflow:visible; max-width:100%; }}
button.template-node.kit-outline {{ border-color:#64748b; }}
button.template-node.kit-text {{ text-decoration:underline; }}
button.template-node.kit-elevated {{ box-shadow:0 2px 8px #0f172a26; }}
button.kit-button:not(:disabled):hover {{ filter:brightness(.94); }}
button:is(.kit-ghost,.kit-text,.kit-outline):not(:disabled):hover {{ background:#eff6ff; }}
button.kit-button:not(:disabled):active {{ box-shadow:inset 0 0 0 2px currentColor; }}
button.kit-toggle[aria-pressed=true] {{ background:#1d4ed8;color:#fff; }}
button.kit-button:disabled {{ cursor:default; }}
.kit-spinner {{ width:1em; height:1em; border:2px solid currentColor; border-inline-end-color:transparent; border-radius:50%; animation:kit-spin .75s linear infinite; }}
@keyframes kit-spin {{ to {{ transform:rotate(360deg); }} }}
@media(pointer:coarse) {{ button.template-node.kit-button {{ width:min(max(44px,var(--kit-width)),100%); min-height:max(44px,var(--kit-height)); }} }}
@media(prefers-reduced-motion:reduce) {{ .kit-spinner {{ animation:none; }} }}
html:has(.offcanvas-drawer[open]),html:has(.offcanvas-drawer[open]) body {{ overflow:hidden; }}
.frame.offcanvas-shell {{ display:block; height:auto; min-height:44px; padding:0; background:transparent; }}
.offcanvas-shell > .offcanvas-trigger {{ min-height:44px; border:0; padding-inline:14px; cursor:pointer; }}
.offcanvas-shell > dialog.offcanvas-drawer {{ position:fixed; inset:0 auto 0 0; width:min(280px,85vw); height:100%; height:100dvh; max-width:none; max-height:none; min-height:0; margin:0; padding:20px 16px; border:0 !important; border-radius:0 !important; background:#fff; box-shadow:8px 0 28px #0000001f !important; overflow:auto; overscroll-behavior:contain; transform:translateX(-100%); transition:transform .28s cubic-bezier(.4,0,.2,1),display .28s allow-discrete,overlay .28s allow-discrete; }}
.offcanvas-shell > dialog.offcanvas-drawer:not([open]) {{ display:none; }}
.offcanvas-shell > dialog.offcanvas-drawer[open] {{ display:grid; grid-template-columns:minmax(0,1fr) 44px; align-content:start; align-items:center; gap:12px; transform:translateX(0); }}
@starting-style {{ .offcanvas-shell > dialog.offcanvas-drawer[open] {{ transform:translateX(-100%); }} }}
.offcanvas-drawer::backdrop {{ background:rgb(17 24 39 / 45%); }}
.offcanvas-drawer .offcanvas-brand {{ display:flex; align-items:center; min-height:44px; }}
.offcanvas-drawer .offcanvas-close {{ min-height:44px; border:0; cursor:pointer; font-size:22px !important; }}
.offcanvas-drawer > .frame.offcanvas-links {{ grid-column:1/-1; min-height:0; display:flex; flex-direction:column; gap:6px; padding-top:12px; border-top:1px solid #e5e7eb; }}
.offcanvas-links :is(.offcanvas-link,.offcanvas-current) {{ display:flex; align-items:center; flex:0 0 auto; min-height:44px; padding-inline:10px; text-decoration:none; }}
.offcanvas-links .offcanvas-link:hover {{ background:#f1f5f9; }}
@media(prefers-reduced-motion:reduce) {{ .offcanvas-shell > dialog.offcanvas-drawer {{ transition:none; }} }}
.frame.toc-rail {{ display:block; width:100%; min-height:0; height:auto; padding:8px 12px; background:white; }}
.toc-disclosure > summary {{ padding:8px 0; color:#0f172a; font-size:14px; font-weight:700; cursor:pointer; }}
.toc-disclosure > .frame.toc-links {{ display:flex; flex-direction:column; gap:0; min-height:0; margin:6px 0; padding:0; border-inline-start:2px solid #e5e7eb; }}
.toc-links :is(.toc-link,.toc-active,.toc-sub) {{ position:relative; inset:auto; width:auto; height:auto; min-height:36px; display:flex; align-items:center; margin-inline-start:-2px; padding:6px 10px 6px 14px; border-inline-start:2px solid transparent; color:#475569; text-decoration:none; font-size:13px; line-height:1.4; }}
.toc-links .toc-sub {{ padding-inline-start:28px; color:#64748b; }}
.toc-links a:hover {{ color:#0f172a; text-decoration:underline; }}
.toc-links a[aria-current=location] {{ color:#1d4ed8; border-inline-start-color:#2563eb; font-weight:600; }}
[data-toc-target] {{ scroll-margin-top:80px; }}
@media(min-width:1120px) {{
 body:has(.page > .toc-rail) {{ padding-inline-end:244px; }}
 .page:has(> .toc-rail) {{ display:flow-root; }}
 .page > .frame.toc-rail {{ position:sticky; top:32px; left:auto; float:right; margin-inline-end:-236px; width:220px; max-height:calc(100dvh - 64px); overflow:auto; z-index:22; }}
 .toc-disclosure > summary {{ list-style:none; pointer-events:none; }}
 .toc-disclosure > summary::-webkit-details-marker {{ display:none; }}
}}
@media(max-width:1119px) {{
 .page:has(> .toc-rail) {{ display:flow-root; }}
 .page > .frame.toc-rail {{ position:relative; inset:auto; margin-bottom:16px; }}
}}
@media(max-width:767px) {{
 .page:has(> .toc-rail) {{ display:grid; }}
 .page > .toc-rail {{ order:-1; }}
}}
.frame.facet-sidebar {{ display:grid; grid-template-columns:minmax(0,1fr) auto; align-content:start; gap:8px; width:min(100%,280px); height:auto; min-height:0; padding:16px; background:#fff; }}
.facet-sidebar > .facet-heading {{ grid-column:1; grid-row:1; min-height:44px; display:flex; align-items:center; }}
.facet-sidebar > .facet-clear {{ grid-column:2; grid-row:1; min-height:44px; border:0; cursor:pointer; }}
.facet-sidebar > :is(.facet-group,.facet-chips,.facet-status) {{ grid-column:1/-1; }}
.facet-sidebar > details.facet-group {{ display:block; min-height:0; padding-block:8px; border-bottom:1px solid #e2e8f0; }}
.facet-group > .facet-summary,.facet-more > summary {{ cursor:pointer; min-height:32px; }}
.facet-group .facet-min,.facet-group .facet-max {{ display:inline-block; width:calc(50% - 4px); padding-inline-end:4px; min-height:0; }}
.facet-min label,.facet-max label,.facet-range label {{ display:grid; gap:2px; font-size:12px; }}
.facet-group input[type=number] {{ width:100%; min-height:36px; padding:4px; border:1px solid #cbd5e1; border-radius:6px; }}
.facet-group .facet-range {{ display:grid; gap:4px; min-height:0; }}
.facet-range input {{ width:100%; }}
.facet-brand-row {{ display:flex; align-items:center; min-height:32px; gap:8px; cursor:pointer; }}
.facet-count {{ margin-inline-start:auto; font-size:12px; color:#64748b; }}
.facet-group button.facet-swatch {{ display:inline-block; width:32px; height:32px; min-height:32px; border:1px solid #cbd5e1; border-radius:50% !important; margin:4px; cursor:pointer; }}
.facet-swatch[aria-pressed=true] {{ outline:2px solid #2563eb; outline-offset:2px; }}
.facet-chips {{ display:flex; flex-wrap:wrap; gap:6px; }}
.facet-chips[hidden] {{ display:none; }}
.facet-chips button {{ border:0; border-radius:9999px; background:#dbeafe; color:#1e3a8a; padding:6px 10px; cursor:pointer; }}
.facet-sidebar .facet-status {{ font-size:12px; color:#475569; }}
@media(min-width:768px) {{
 body:has(.page > .facet-sidebar) {{ padding-inline-start:280px; }}
 .page > .frame.facet-sidebar {{ position:fixed; inset:0 auto auto 0; width:280px; height:100vh; height:100dvh; overflow-y:auto; z-index:46; }}
}}
.frame.drill-sidebar {{ display:block; width:min(100%,260px); height:280px; min-height:0; overflow:hidden; padding:0; background:#fff; }}
.drill-sidebar > .drill-track {{ display:flex; width:100%; height:100%; transition:transform .25s cubic-bezier(.4,0,.2,1); }}
.drill-track > .frame.drill-panel {{ position:relative; inset:auto; display:flex; flex:0 0 100%; flex-direction:column; gap:4px; width:100%; min-width:100%; height:100%; min-height:0; padding:12px 14px; border:none !important; overflow-y:auto; overscroll-behavior:contain; }}
.drill-panel .drill-title {{ flex:0 0 auto; display:flex; align-items:center; min-height:44px; }}
.drill-panel :is(.drill-link,.drill-next,.drill-back) {{ flex:0 0 auto; display:flex; align-items:center; justify-content:space-between; padding:0 8px; min-height:44px; width:100%; border:0; text-align:left; text-decoration:none; }}
.drill-panel :is(.drill-next,.drill-back) {{ cursor:pointer; }}
.drill-panel .drill-next::after {{ content:"›" / ""; font-size:20px; }}
.drill-panel .drill-back {{ position:sticky; top:0; z-index:1; background:white; }}
.drill-panel .drill-link:hover,.drill-panel .drill-back:hover {{ background:#f1f5f9; }}
@media(min-width:768px) {{
 body:has(.page > .drill-sidebar) {{ padding-inline-start:260px; }}
 .page > .frame.drill-sidebar {{ position:fixed; inset:0 auto auto 0; width:260px; height:100vh; height:100dvh; z-index:46; }}
}}
@media(prefers-reduced-motion:reduce) {{ .drill-sidebar > .drill-track {{ transition:none; }} }}
.frame.dual-shell {{ display:grid; grid-template-columns:64px minmax(0,220px); align-items:stretch; gap:0; width:min(100%,284px); height:auto; min-height:320px; padding:0; }}
.frame.dual-shell.dual-collapsed {{ width:64px; grid-template-columns:64px; }}
.dual-shell > .frame.dual-primary {{ display:flex; flex-direction:column; align-items:center; gap:8px; padding:14px 0; min-height:0; overflow:auto; }}
.dual-primary :is(.dual-module,.dual-avatar,.dual-reopen) {{ flex:0 0 44px; width:44px; min-height:44px; display:grid; place-items:center; border:0; border-radius:8px; padding:0; }}
.dual-primary .dual-module,.dual-reopen {{ background:transparent !important; color:#fff; cursor:pointer; }}
.dual-primary .dual-module[aria-pressed=true],.dual-primary .dual-module:hover,.dual-reopen:hover {{ background:#374151 !important; }}
.dual-primary .dual-avatar {{ margin-top:auto; border-radius:50% !important; }}
.dual-primary .dual-reopen {{ display:none; order:1; font-size:22px; }}
.dual-collapsed .dual-primary .dual-reopen {{ display:grid; }}
.dual-shell > .frame.dual-secondary {{ display:grid; grid-template-columns:minmax(0,1fr) 44px; grid-template-rows:auto minmax(0,1fr); align-items:start; gap:8px; padding:14px; border-inline-end:1px solid #e5e7eb; min-height:0; }}
.dual-shell > .dual-secondary[hidden] {{ display:none; }}
.dual-secondary .dual-heading {{ display:flex; align-items:center; min-height:44px; }}
.dual-secondary .dual-toggle {{ min-height:44px; border:0; cursor:pointer; }}
.dual-secondary > .frame.dual-links {{ grid-column:1/-1; display:flex; flex-direction:column; gap:4px; min-height:0; overflow-y:auto; }}
.dual-links .dual-group {{ margin:0; padding:8px; font-size:11px; font-weight:700; color:#64748b; }}
.dual-links :is(.dual-link,.dual-current) {{ display:flex; align-items:center; padding:0 8px; min-height:44px; font-size:14px; color:#334155; text-decoration:none; border-radius:6px; }}
.dual-links .dual-link:hover {{ background:#e2e8f0; }}
@media(min-width:768px) {{
 body:has(.page > .dual-shell) {{ padding-inline-start:284px; }}
 body:has(.page > .dual-shell.dual-collapsed) {{ padding-inline-start:64px; }}
 .page > .frame.dual-shell {{ position:fixed; inset:0 auto auto 0; height:100vh; height:100dvh; z-index:45; }}
}}
.frame.tree-sidebar {{ display:flex; flex-direction:column; gap:8px; padding:14px; height:auto; min-height:0; background:#fff; }}
.tree-sidebar > .tree-title {{ display:flex; align-items:center; min-height:44px; flex:0 0 auto; }}
.tree-sidebar > .tree-nav {{ display:flex; flex-direction:column; flex:1 1 auto; gap:2px; min-height:0; }}
.tree-sidebar :is(details.tree-branch,details.tree-branch-closed) {{ display:block; min-height:0; }}
.tree-sidebar details > .frame.tree-children {{ min-height:0; display:flex; flex-direction:column; gap:2px; margin-inline-start:5px; padding-inline-start:8px; border-inline-start:1px solid #e5e7eb; }}
.tree-sidebar details:not([open]) > .tree-children {{ display:none; }}
.tree-sidebar :is(.tree-folder,.tree-link,.tree-active) {{ display:flex; align-items:center; gap:6px; flex:0 0 auto; min-height:44px; padding-inline:8px; text-decoration:none; border-radius:6px !important; }}
.tree-sidebar .tree-folder {{ cursor:pointer; list-style:none; }}
.tree-folder::-webkit-details-marker {{ display:none; }}
.tree-folder::before {{ content:"▸"; flex:none; color:#64748b; transition:transform .15s ease; }}
.tree-sidebar details[open] > .tree-folder::before {{ transform:rotate(90deg); }}
.tree-sidebar :is(.tree-folder,.tree-link):hover {{ background:#f1f5f9; }}
@media(min-width:768px) {{
 body:has(.page > .tree-sidebar) {{ padding-inline-start:260px; }}
 .page > .frame.tree-sidebar {{ position:fixed; inset:0 auto auto 0; width:260px; height:100vh; height:100dvh; z-index:44; }}
 .page > .tree-sidebar > .tree-nav {{ overflow-y:auto; overscroll-behavior:contain; }}
}}
@media(prefers-reduced-motion:reduce) {{ .tree-folder::before {{ transition:none; }} }}
.frame.hover-rail {{ display:flex; flex-direction:column; gap:12px; height:auto; min-height:0; width:100%; padding:12px; background:#fff; }}
.hover-rail > :is(.hover-header,.hover-nav) {{ display:flex; flex-flow:column nowrap; min-height:0; gap:6px; }}
.hover-rail :is(.hover-brand,.hover-link,.hover-active,.hover-pin) {{ display:flex; align-items:center; gap:12px; flex:0 0 auto; min-height:44px; padding-inline:10px; text-decoration:none; white-space:nowrap; }}
.hover-icon {{ display:grid; place-items:center; flex:0 0 22px; }}
.hover-rail .hover-link:hover {{ background:#f1f5f9; }}
.hover-rail .hover-pin {{ border:0; cursor:pointer; }}
.hover-rail .hover-pin[aria-pressed=true] {{ background:#dbeafe; }}
@media(min-width:768px) {{
 body:has(.page > .hover-rail) {{ padding-inline-start:68px; }}
 body:has(.page > .hover-rail.hover-pinned) {{ padding-inline-start:240px; }}
 .page > .frame.hover-rail {{ position:fixed; inset:0 auto auto 0; width:68px; height:100vh; height:100dvh; z-index:43; overflow:hidden; transition:width .22s ease,box-shadow .22s ease; }}
 .page > .hover-rail > .hover-nav {{ overflow-y:auto; overflow-x:hidden; }}
 .page > .hover-rail .hover-label {{ opacity:0; transition:opacity .15s ease; }}
 .page > .frame.hover-rail:is(:focus-within,.hover-pinned) {{ width:240px; box-shadow:8px 0 24px #00000014; }}
 .page > .hover-rail:is(:focus-within,.hover-pinned) .hover-label {{ opacity:1; }}
 .page > .hover-rail > .hover-pin {{ margin-top:auto; }}
}}
@media(min-width:768px) and (hover:hover) and (pointer:fine) {{
 .page > .frame.hover-rail:hover {{ width:240px; box-shadow:8px 0 24px #00000014; transition-delay:.12s; }}
 .page > .hover-rail:hover .hover-label {{ opacity:1; transition-delay:.12s; }}
}}
@media(max-width:767px) {{ .hover-rail > .hover-pin {{ display:none; }} }}
@media(prefers-reduced-motion:reduce) {{ .page > .frame.hover-rail,.page > .hover-rail .hover-label {{ transition:none; }} }}
body:has(.page > .inset-sidebar) {{ background:#f3f4f6; }}
.frame.inset-sidebar {{ display:flex; flex-direction:column; gap:16px; height:auto; min-height:0; padding:16px; background:#fff; border:1px solid #0000000f !important; border-radius:16px !important; box-shadow:0 4px 20px #0000000a !important; }}
.inset-sidebar > .frame.inset-nav {{ display:flex; flex-flow:column nowrap; gap:4px; flex:1 1 auto; min-height:0; }}
.inset-sidebar :is(.inset-brand,.inset-link,.inset-active,.inset-user) {{ display:flex; align-items:center; gap:10px; flex:0 0 auto; min-height:44px; padding-inline:10px; text-decoration:none; }}
.inset-sidebar .inset-link:hover {{ background:#f1f5f9; }}
.inset-icon {{ display:grid; place-items:center; flex:0 0 24px; }}
.inset-user .inset-icon {{ height:26px; border-radius:50%; background:#e0e7ff; color:#4338ca; font-size:11px; }}
@media(min-width:768px) {{
 body:has(.page > .inset-sidebar) {{ padding:16px 16px 16px 272px; }}
 .page:has(> .inset-sidebar) {{ min-height:calc(100vh - 32px); background:#fff; border:1px solid #0000000f; border-radius:16px; }}
 .page > .frame.inset-sidebar {{ position:fixed; inset:16px auto auto 16px; width:240px; height:calc(100vh - 32px); height:calc(100dvh - 32px); z-index:42; }}
 .page > .inset-sidebar > .inset-nav {{ overflow-y:auto; overscroll-behavior:contain; }}
 .page > .inset-sidebar > .inset-user {{ margin-top:auto; min-height:52px; }}
}}
.frame.mini-sidebar {{ --rail-size:248px; display:flex; flex-direction:column; gap:16px; width:min(100%,var(--rail-size)); height:auto; min-height:0; padding:12px; background:#fff; transition:width .25s ease; }}
.frame.mini-sidebar.mini-collapsed {{ --rail-size:68px; }}
.mini-sidebar > .frame.mini-header {{ display:flex; flex-direction:row; align-items:center; justify-content:space-between; min-height:44px; flex:0 0 auto; }}
.mini-sidebar > .frame.mini-nav {{ display:flex; flex-direction:column; gap:6px; min-height:0; }}
.mini-sidebar .mini-brand,.mini-sidebar :is(.mini-link,.mini-active) {{ display:flex; align-items:center; gap:10px; min-height:44px; padding-inline:8px; white-space:nowrap; text-decoration:none; }}
.mini-sidebar .mini-toggle {{ flex:0 0 44px; min-height:44px; border:0; cursor:pointer; }}
.mini-sidebar .mini-link:hover {{ background:#f1f5f9; }}
.mini-sidebar .mini-icon {{ display:grid; flex:0 0 24px; place-items:center; }}
.mini-collapsed .mini-header {{ justify-content:center !important; }}
.mini-collapsed .mini-brand {{ display:none; }}
.mini-collapsed :is(.mini-link,.mini-active) {{ justify-content:center; padding-inline:0; }}
.mini-collapsed .mini-label {{ position:absolute; width:1px; height:1px; padding:0; overflow:hidden; clip-path:inset(50%); }}
.mini-collapsed :is(.mini-link,.mini-active):is(:hover,:focus-visible)::after {{ content:attr(data-tooltip); position:absolute; left:calc(100% + 8px); z-index:1; padding:5px 10px; border-radius:6px; background:#111827; color:#fff; font-size:12px; pointer-events:none; }}
@media(min-width:768px) {{
 body:has(.page > .mini-sidebar) {{ padding-inline-start:248px; transition:padding-inline-start .25s ease; }}
 body:has(.page > .mini-sidebar.mini-collapsed) {{ padding-inline-start:68px; }}
 .page > .frame.mini-sidebar {{ position:fixed; inset:0 auto auto 0; height:100vh; height:100dvh; z-index:41; }}
}}
@media(prefers-reduced-motion:reduce) {{ .frame.mini-sidebar,body:has(.page > .mini-sidebar) {{ transition:none; }} }}
.frame.dock-sidebar {{ display:flex; flex-direction:column; gap:12px; padding:16px; height:auto; min-height:0; width:100%; background:#fff; }}
.dock-sidebar > .dock-brand {{ display:flex; align-items:center; gap:10px; flex:0 0 auto; min-height:44px; }}
.dock-sidebar > .frame.dock-nav {{ display:flex; flex-direction:column; gap:2px; flex:1 1 auto; min-height:0; }}
.dock-sidebar > .frame.dock-footer {{ display:flex; flex-direction:column; gap:2px; flex:0 0 auto; min-height:0; padding-top:8px; border-top:1px solid #e2e8f0; }}
.dock-sidebar .dock-group {{ display:flex; align-items:center; min-height:30px; flex:0 0 auto; padding-inline:8px; letter-spacing:.06em; }}
.dock-sidebar :is(.dock-link,.dock-active,.dock-user) {{ display:flex; align-items:center; gap:10px; flex:0 0 auto; min-height:44px; padding-inline:8px; text-decoration:none; }}
.dock-sidebar .dock-link:hover {{ background:#f1f5f9; }}
.dock-icon {{ display:grid; flex:0 0 24px; place-items:center; }}
.dock-user .dock-icon {{ height:26px; border-radius:50%; background:#dbeafe; color:#1d4ed8; font-size:11px; font-weight:700; }}
@media(min-width:768px) {{
 body:has(.page > .dock-sidebar) {{ padding-inline-start:256px; }}
 .page > .frame.dock-sidebar {{ position:fixed; inset:0 auto auto 0; width:256px; z-index:40; height:100vh; height:100dvh; }}
 .page > .dock-sidebar > .dock-nav {{ overflow-y:auto; overscroll-behavior:contain; }}
 .page > .dock-sidebar > .dock-footer {{ margin-top:auto; }}
}}
.frame.sidebar-template {{ display:flex; flex-direction:column; gap:8px; height:auto; min-height:0; padding:16px; }}
.sidebar-template > .frame.sidebar-links {{ display:flex; flex-direction:column; gap:4px; min-height:0; }}
.sidebar-template .sidebar-group {{ min-height:32px; display:flex; align-items:center; letter-spacing:.06em; }}
.sidebar-template :is(.sidebar-link,.sidebar-current) {{ display:flex; align-items:center; min-height:44px; padding-inline:8px; border-radius:8px; text-decoration:none; }}
.sidebar-template .sidebar-link:hover {{ background:#e2e8f0; }}
@media(max-width:767px) {{ .frame.sidebar-template {{ width:100%; }} }}
.page:has(> .sticky-subnav) {{ display:flow-root; }}
.frame.sticky-subnav {{ position:sticky; top:var(--subnav-offset,0px); left:calc(var(--sx)*100%); z-index:30; width:calc(var(--sw)*100%); height:auto; min-height:51px; display:block; padding:0; margin-top:calc(var(--sy) * {height} / {width} * min(100vw,{width}px)); background:#fff; }}
@supports (backdrop-filter:blur(10px)) {{ .frame.sticky-subnav {{ background:rgb(255 255 255 / 92%); backdrop-filter:blur(10px); }} }}
.sticky-tab-row {{ display:flex; align-items:stretch; gap:clamp(18px,3vw,28px); min-height:48px; max-width:1200px; padding-inline:clamp(12px,3vw,24px); margin:auto; overflow-x:auto; scrollbar-width:thin; }}
.sticky-tab-row .sticky-tab {{ position:relative; inset:auto; display:inline-flex; flex:0 0 auto; align-items:center; width:auto; height:auto; min-height:44px; color:#475569; white-space:nowrap; text-decoration:none; border-bottom:2px solid transparent; }}
.sticky-tab-row .sticky-tab[aria-current=location] {{ color:#1d4ed8; border-bottom-color:#2563eb; }}
.sticky-tab-row .sticky-tab:focus-visible {{ outline-offset:-3px; }}
.sticky-progress-rail {{ height:3px; background:#e2e8f0; }}
.sticky-progress-fill {{ height:100%; background:#2563eb; transform:scaleX(var(--scroll-progress,0)); transform-origin:left; transition:transform .1s linear; }}
[data-subnav-target] {{ scroll-margin-top:calc(68px + var(--subnav-offset,0px)); }}
@media(max-width:767px) {{
 .page:has(> .sticky-subnav) {{ display:grid; }}
 .frame.sticky-subnav {{ width:100%; left:auto; margin-top:0; }}
}}
@media(prefers-reduced-motion:reduce) {{ .sticky-progress-fill {{ transition:none; }} }}
.frame.workspace-topbar {{ display:flex; flex-flow:row nowrap; align-items:center; gap:8px; min-height:52px; height:auto; padding:0 clamp(6px,2vw,20px); z-index:23; }}
.workspace-topbar > button.text {{ flex:0 0 auto; min-height:44px; padding:0 8px; border:0; cursor:pointer; }}
.workspace-topbar .workspace-toggle {{ width:44px; }}
.workspace-topbar > .workspace-avatar {{ flex:0 0 34px; min-height:34px; display:grid; place-items:center; border-radius:50% !important; }}
.workspace-topbar > .frame.workspace-crumbs {{ display:flex; flex-flow:row nowrap; align-items:center; flex:1 1 0; gap:8px; min-width:0; min-height:44px; }}
.crumb-piece {{ display:flex; align-items:center; min-width:0; gap:8px; }}
.workspace-crumbs a,.workspace-crumbs .crumb-current {{ position:relative; inset:auto; width:auto; height:auto; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; text-decoration:none; }}
.workspace-crumbs a:hover {{ text-decoration:underline; }}
.crumb-separator {{ color:#64748b; }}
.crumb-overflow,.crumb-compact-separator {{ display:none; }}
.workspace-topbar > dialog.workspace-drawer {{ position:fixed; inset:0 auto 0 0; margin:0; height:100%; max-height:none; width:min(85vw,320px); max-width:none; padding:20px; border:0; color:#0f172a; }}
.workspace-drawer nav {{ display:grid; gap:12px; padding-block:20px; }}
.workspace-status:not(:empty) {{ position:absolute; inset:100% 12px auto auto; padding:8px 12px; background:#0f172a; color:white; border-radius:8px; }}
@media(max-width:680px) {{
  .frame.workspace-topbar {{ position:relative; inset:auto; gap:4px; }}
  .workspace-topbar > .frame.workspace-crumbs,.crumb-piece {{ gap:4px; }}
  .crumb-middle {{ display:none; }}
  .crumb-overflow,.crumb-compact-separator {{ display:block; flex:none; }}
  .crumb-overflow summary {{ cursor:pointer; list-style:none; padding:8px 4px; }}
  .crumb-overflow summary::-webkit-details-marker {{ display:none; }}
.crumb-overflow summary svg {{ vertical-align:middle; width:16px; height:16px; }}
  .crumb-overflow > a {{ position:absolute; inset:100% auto auto 16px; z-index:1; display:block; padding:12px; border:1px solid #e2e8f0; border-radius:8px; background:white; }}
}}
.frame.command-navbar {{ display:grid; grid-template-columns:minmax(0,1fr) minmax(0,480px) minmax(0,1fr); align-items:center; gap:0; height:auto; min-height:60px; padding:0 24px; }}
.command-navbar > .command-brand {{ grid-column:1; text-decoration:none; }}
.command-navbar > button.command-trigger {{ grid-column:2; display:flex; align-items:center; justify-content:space-between; gap:12px; min-width:0; min-height:44px; padding:0 12px; border:1px solid #e5e7eb; border-radius:8px !important; cursor:pointer; }}
.command-trigger span {{ overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
.command-trigger kbd {{ flex:none; padding:2px 6px; border:1px solid #cbd5e1; border-radius:4px; background:white; color:#334155; }}
.command-navbar > .command-bell,.command-navbar > .command-avatar {{ grid-column:3; grid-row:1; justify-self:end; }}
.command-navbar > .command-bell {{ margin-inline-end:40px; padding-inline:8px; }}
.command-navbar > .command-avatar {{ display:grid; place-items:center; width:36px; height:36px; min-height:36px; border-radius:50% !important; }}
.command-navbar > dialog.command-palette {{ position:fixed; inset:0; width:min(92vw,560px); max-height:80vh; margin:auto; padding:16px; overflow:auto; border:1px solid #cbd5e1; border-radius:14px; background:white; color:#0f172a; }}
.command-palette::backdrop {{ background:#0f172a88; }}
.command-navbar > dialog.command-dark {{ background:#0f172a; color:#fff; }}
.command-find {{ display:flex; gap:8px; align-items:center; }}
.command-find input {{ flex:1; min-width:0; }}
.command-find form button,.command-results button {{ color:inherit; background:transparent; border:1px solid currentColor; border-radius:8px; }}
.command-results h2 {{ font-size:13px; margin-block:12px 4px; }}
.command-results a,.command-results button {{ display:flex; align-items:center; min-height:44px; color:inherit; padding:0 10px; text-decoration:none; }}
.command-results :is(a,button):hover {{ background:#64748b22; }}
.command-palette [hidden] {{ display:none !important; }}
@media(max-width:680px) {{
 .frame.command-navbar {{ grid-template-columns:1fr auto; padding:8px 12px; gap:4px; }}
 .command-navbar > button.command-trigger {{ grid-column:1/-1; grid-row:2; }}
 .command-navbar > .command-bell,.command-navbar > .command-avatar {{ grid-column:2; }}
}}
.frame.editorial-top {{ position:fixed; inset:0 0 auto; z-index:100; display:flex; flex-flow:row nowrap; justify-content:space-between; align-items:center; width:100%; height:76px; min-height:76px; padding:0 clamp(16px,4vw,40px); background:transparent; pointer-events:none; }}
.editorial-top > a.text,.editorial-top > button.text {{ display:inline-flex; align-items:center; flex:0 0 auto; min-height:44px; pointer-events:auto; text-decoration:none; }}
.editorial-brand {{ letter-spacing:.08em; }}
.editorial-trigger,.editorial-close {{ cursor:pointer; border:0; }}
html.editorial-menu-open,html.editorial-menu-open body {{ overflow:hidden; }}
.editorial-top > dialog.editorial-overlay {{ position:fixed; inset:0; width:100%; height:100%; height:100dvh; max-width:none; max-height:none; margin:0; padding:clamp(20px,5vw,72px); border:0; background:var(--fill); color:white; overflow:auto; overscroll-behavior:contain; pointer-events:auto; }}
.editorial-top > .editorial-overlay:not([open]) {{ display:none; }}
.editorial-top > .editorial-overlay[open] {{ display:block; animation:editorial-enter .28s ease-out both; }}
.editorial-overlay::backdrop {{ background:#111827; }}
.editorial-overlay > .editorial-close {{ display:block; margin-inline-start:auto; min-height:44px; padding-inline:16px; border:1px solid #94a3b8; border-radius:9999px !important; }}
.editorial-overlay > .frame.editorial-grid {{ display:grid; grid-template-columns:minmax(0,2fr) minmax(0,1fr); gap:clamp(24px,5vw,72px); max-width:1200px; margin:clamp(20px,6vh,70px) auto; }}
.editorial-grid > .frame {{ display:flex; flex-direction:column; align-items:flex-start; gap:8px; }}
.editorial-grid .editorial-destination {{ font-size:clamp(36px,6vw,72px) !important; line-height:1.08 !important; text-decoration:none; }}
.editorial-meta a {{ min-height:44px; display:inline-flex; align-items:center; }}
.editorial-destination:hover {{ text-decoration:underline; }}
@keyframes editorial-enter {{ from {{ opacity:0; }} to {{ opacity:1; }} }}
@media(max-width:680px) {{ .editorial-overlay > .frame.editorial-grid {{ grid-template-columns:1fr; }} }}
@media(prefers-reduced-motion:reduce) {{ .editorial-top > .editorial-overlay[open] {{ animation:none; }} }}
.frame.mega-navbar {{ display:flex; flex-flow:row wrap; align-items:center; gap:clamp(8px,3vw,32px); height:auto; min-height:70px; padding:0 clamp(12px,3vw,32px); z-index:22; }}
.mega-navbar > .mega-brand {{ margin-inline-end:auto; }}
.mega-navbar > a.text {{ flex:0 0 auto; width:auto; min-height:44px; display:inline-flex; align-items:center; text-decoration:none; }}
.mega-navbar > .nav-disclosure {{ position:static; }}
.mega-navbar .nav-disclosure > .mega-panel {{ position:absolute; inset:100% 0 auto; display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:24px; width:100%; height:auto; max-height:70vh; overflow:auto; padding:24px clamp(12px,3vw,32px); box-shadow:0 16px 32px #00000014; }}
.mega-navbar .nav-disclosure:not([open]) > .mega-panel {{ display:none; }}
.mega-panel > .frame {{ display:flex; flex-direction:column; gap:4px; min-width:0; min-height:0; }}
.mega-panel .mega-featured {{ padding:16px; }}
.mega-panel .mega-item {{ display:flex; align-items:center; min-height:44px; text-decoration:none; }}
.mega-panel .mega-item:hover {{ text-decoration:underline; }}
@media(max-width:767px) {{
  .frame.mega-navbar {{ position:relative; inset:auto; flex-direction:row; }}
  .mega-navbar .nav-disclosure > .mega-panel {{ grid-template-columns:1fr; gap:16px; }}
}}
.frame.dropdown-navbar {{ display:flex; flex-flow:row wrap; align-items:center; gap:clamp(6px,2vw,28px); height:auto; min-height:68px; padding:0 clamp(10px,3vw,32px); z-index:22; }}
.dropdown-navbar > .dropdown-brand {{ margin-inline-end:auto; }}
.dropdown-navbar > a.text {{ flex:0 0 auto; width:auto; min-height:44px; display:inline-flex; align-items:center; text-decoration:none; }}
.nav-disclosure {{ position:relative; }}
.nav-disclosure > summary {{ display:flex; align-items:center; gap:6px; min-height:44px; list-style:none; cursor:pointer; }}
.nav-disclosure > summary::-webkit-details-marker {{ display:none; }}
.nav-disclosure > summary::after {{ content:""; width:6px; height:6px; border:solid currentColor; border-width:0 1.5px 1.5px 0; transform:translateY(-2px) rotate(45deg); }}
.nav-disclosure[open] > summary::after {{ transform:translateY(2px) rotate(225deg); }}
.nav-disclosure > .dropdown-panel {{ position:absolute; inset:100% auto auto 0; display:block; width:min(216px,85vw); height:auto; margin:8px 0 0; padding:8px; list-style:none; background:#fff; box-shadow:0 10px 25px #00000014; }}
.nav-disclosure:not([open]) > .dropdown-panel {{ display:none; }}
.dropdown-panel .dropdown-item {{ position:static; display:flex; align-items:center; width:auto; min-height:44px; padding:0 12px; border-radius:6px !important; text-decoration:none; }}
.dropdown-panel .dropdown-item:hover,.dropdown-panel .dropdown-item:focus-visible {{ background:#f3f4f6; }}
@media(max-width:680px) {{
  .frame.dropdown-navbar {{ flex-direction:row; }}
  .nav-disclosure {{ position:static; }}
  .nav-disclosure > .dropdown-panel {{ position:absolute; inset:100% 8px auto auto; }}
  .frame.dropdown-navbar {{ position:relative; inset:auto; }}
}}
.frame.trigger-bar {{ position:fixed; inset:0 0 auto; z-index:100; display:flex; flex-flow:row nowrap; justify-content:space-between; align-items:center; min-height:80px; height:80px; width:100%; padding:0 clamp(16px,4vw,40px); background:transparent; pointer-events:none; }}
.trigger-bar > .text {{ min-height:44px; flex:0 0 auto; pointer-events:auto; display:inline-flex; align-items:center; gap:12px; }}
.trigger-brand {{ text-decoration:none; letter-spacing:.08em; }}
.trigger-button {{ border:0; text-transform:uppercase; letter-spacing:.08em; cursor:pointer; }}
.trigger-lines {{ width:24px; height:8px; border-block:2px solid currentColor; }}
.trigger-overlay {{ position:fixed; inset:0; width:100%; height:100%; max-width:none; max-height:none; margin:0; padding:clamp(24px,6vw,88px); border:0; background:#0f172a; color:#f8fafc; pointer-events:auto; overflow:auto; }}
.trigger-overlay::backdrop {{ background:#0f172a; }}
.trigger-overlay form {{ display:flex; justify-content:flex-end; }}
.trigger-overlay form button {{ background:transparent; color:inherit; border:1px solid #94a3b8; border-radius:9999px; padding:0 16px; cursor:pointer; }}
.trigger-overlay nav {{ display:grid; justify-items:start; gap:8px; margin-block:clamp(24px,7vh,80px); }}
.trigger-overlay a {{ color:inherit; text-decoration:none; font-size:clamp(36px,9vw,112px); line-height:1.05; }}
.trigger-overlay a:hover {{ text-decoration:underline; }}
.frame.promo-header {{ --promo-height:36px; position:sticky; top:calc(-1 * var(--promo-height)); left:calc(var(--sx)*100%); z-index:21; width:calc(var(--sw)*100%); height:auto; min-height:0; display:block; padding:0; }}
.frame.promo-header.promo-dismissed {{ --promo-height:0px; }}
.promo-header > .frame.promo-strip {{ position:relative; display:flex; flex-flow:row wrap; align-items:center; justify-content:center; min-height:var(--promo-height); gap:4px 8px; padding:0 48px; }}
.promo-header > .promo-strip[hidden] {{ display:none; }}
.promo-header .promo-strip > .text {{ flex:0 0 auto; min-height:0; }}
.promo-header .promo-strip > a {{ text-decoration:underline; }}
.promo-header .promo-strip > button.promo-dismiss {{ position:absolute; top:50%; right:4px; transform:translateY(-50%); width:32px; min-height:32px; padding:0; border:0; background:transparent; cursor:pointer; }}
.promo-header > .frame.promo-main {{ display:flex; flex-flow:row wrap; align-items:center; justify-content:center; gap:clamp(8px,2vw,28px); min-height:68px; padding:0 32px; border-bottom:1px solid #e5e7eb; }}
.promo-header .promo-main > a {{ display:inline-flex; align-items:center; min-height:44px; flex:0 0 auto; text-decoration:none; white-space:nowrap; }}
.promo-main .promo-brand {{ margin-inline-end:auto; }}
.promo-main .promo-cart {{ margin-inline-start:auto; }}
.promo-main a:hover {{ text-decoration:underline; }}
@media(max-width:680px) {{
 .frame.promo-header:not(.promo-dismissed) {{ --promo-height:48px; }}
 .frame.promo-header {{ width:100%; left:auto; }}
 .promo-header > .frame.promo-main {{ padding-inline:12px; }}
}}
.frame.double-navbar {{ --utility-height:60px; position:sticky; top:calc(-1 * var(--utility-height)); left:calc(var(--sx)*100%); z-index:20; width:calc(var(--sw)*100%); height:auto; min-height:0; display:block; padding:0; background:#fff; }}
.double-navbar > .frame.double-top {{ height:var(--utility-height); min-height:0; display:grid; grid-template-columns:auto minmax(0,1fr) auto auto; align-items:center; gap:clamp(8px,2vw,24px); padding:0 32px; border-bottom:1px solid #e5e7eb; }}
.double-navbar > .frame.double-bottom {{ min-height:44px; display:flex; flex-flow:row nowrap; align-items:center; gap:28px; padding:0 32px; overflow-x:auto; scrollbar-width:thin; }}
.double-navbar a {{ display:inline-flex; align-items:center; min-height:44px; text-decoration:none; white-space:nowrap; }}
.double-navbar a:hover {{ text-decoration:underline; }}
.double-navbar input {{ width:100%; min-height:44px; }}
.double-navbar .double-top > .text {{ min-width:0; }}
.double-navbar .double-bottom > .text {{ flex:0 0 auto; }}
@media(max-width:680px) {{
 .frame.double-navbar {{ --utility-height:104px; width:100%; left:auto; }}
 .double-navbar > .frame.double-top {{ grid-template-columns:minmax(0,1fr) auto auto; grid-template-rows:44px 44px; gap:4px 12px; padding:4px 12px; }}
 .double-navbar .double-top > div.text {{ grid-column:1/-1; grid-row:2; }}
 .double-navbar > .frame.double-bottom {{ gap:14px; padding-inline:12px; }}
}}
.frame.floating-pill-nav {{ position:fixed; inset: max(20px, env(safe-area-inset-top)) auto auto 50%; translate:-50% 0; z-index:1000; display:flex; flex-flow:row wrap; align-items:center; justify-content:center; width:max-content; height:auto; max-width:90vw; gap:clamp(4px,2vw,24px); padding:9px clamp(8px,2vw,20px); background:#fff; border:1px solid #00000014 !important; border-radius:9999px !important; box-shadow:0 8px 24px #00000014 !important; }}
@supports (backdrop-filter:blur(12px)) or (-webkit-backdrop-filter:blur(12px)) {{
  .frame.floating-pill-nav {{ background:rgb(255 255 255 / 80%); backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px); }}
}}
.frame.floating-pill-nav .text {{ flex:0 0 auto; display:inline-flex; align-items:center; justify-content:center; min-height:44px; padding:0 8px; text-decoration:none; }}
.frame.floating-pill-nav .pill-action {{ padding-inline:14px; }}
.floating-pill-nav .pill-link:hover {{ background:#e2e8f0; }}
@media(max-width:440px) {{ .frame.floating-pill-nav {{ gap:2px; }} }}
.template-node.text {{ background: var(--ui-fill, transparent); }}
.frame.template-node > .template-node {{ min-height:0; flex:1 1 0; }}
.frame.template-node > .template-node.text {{ min-height:2em; }}
.frame.template-node > details.template-node {{ display:block; }}
.template-node button, button.template-node {{ min-height:44px; cursor:pointer; }}
.template-node :is(input[type=text],input[type=email],input[type=search],input[type=date],input[type=file],textarea,select) {{ width:100%; min-height:44px; border:1px solid #64748b; border-radius:8px; padding:8px; font:inherit; }}
.template-node :focus-visible, .template-node:focus-visible {{outline:2px solid #1d4ed8;outline-offset:2px;}}
.template-node table {{ width:100%; border-collapse:collapse; }}
.template-node :is(th,td) {{ padding:8px; text-align:left; border-bottom:1px solid #e2e8f0; }}
.template-node.frame ul {{ padding-inline-start:24px; }}
.template-node.frame > summary {{ cursor:pointer; }}
.frame {{ display:var(--desktop-display); flex-wrap:wrap; flex-direction:var(--desktop-direction); grid-template-columns:var(--desktop-tracks); align-content:start; padding:var(--pad); gap:var(--gap); }}
.frame > .object {{ position:relative; inset:auto; width:auto; height:auto; min-width:0; min-height:max(4px,calc(var(--sh)*{height}px)); flex:1 1 min(100%, 120px); }}
.frame > .text {{ overflow:visible; }}
.icon, .path, .curve {{ background: transparent; }}
.icon svg, .path svg, .curve svg, .polygon svg, .star svg {{ display:block; width:100%; height:100%; overflow:visible; }}
@keyframes object-motion {{ from {{ transform:var(--base); opacity:1; }} to {{ transform:var(--base) var(--end); opacity:var(--end-opacity); }} }}
@keyframes preset-fade {{ from {{ opacity:0; }} to {{ opacity:1; }} }}
@keyframes preset-slide {{ from {{ opacity:0; transform:var(--base) translateY(24px); }} to {{ opacity:1; transform:var(--base); }} }}
@keyframes preset-pulse {{ 50% {{ transform:var(--base) scale(1.12); }} }}
@media (prefers-reduced-motion: reduce) {{ .object {{ animation:none !important; }} }}
@media (max-width: 767px) {{
  .page {{ display: grid; gap: var(--section-gap); padding: var(--gutter); max-width: var(--container-max); aspect-ratio: auto; }}
  .frame {{ display:var(--mobile-display); flex-direction:var(--mobile-direction); grid-template-columns:var(--mobile-tracks); gap:var(--mobile-gap, var(--gap)); }}
  .frame > .object, .frame.template-node > .template-node {{ flex-basis:auto; }}
  .object {{ position: static; width: 100%; height: auto; min-height: max(4px, calc(var(--sh) * {height}px)); }}
}}
{canvas_css}
{behaviour_css}
{responsive_css}
{handoff_css}
.prototype-hidden {{display:none!important}}
.prototype-overlay {{z-index:500!important}}
[data-prototype] > video {{display:block;width:100%;height:100%;object-fit:contain}}'''


def _render_page(title, design, navigation='files', page_urls=None):
    exact = design.get('placement') == 'canvas'
    mobile = design['mobile']
    # Fill canvas defaults so a minimal/legacy node renders like a canvas node
    # instead of raising a KeyError. Same table as tools.js.
    design = dict(design, items=[node_defaults.with_defaults(o) if isinstance(o, dict) else o
                                for o in design['items']])
    default_width=390 if mobile else 1440
    preset=design.get('viewport')
    width=preset if type(preset) is int and preset in (375,390,768,1440) else default_width
    fold={375:812,390:844,768:1024,1440:810}[width]
    height = max(fold, min(4000, int(design.get('height', fold))))
    design_sections = {o.get('uid'): o.get('parentUid') for o in design['items'] if o['kind'] == 'Design Section' and o.get('uid')}
    # Content-addressed ids for the emitted markup: stable across renames,
    # selection changes and interaction rewiring.
    id_map = content_hash.hash_tree(design['items'])
    seen_section_ids = {}
    items = []
    for obj in design['items']:
        if obj['kind'] in ('Design Section','Group'): continue
        obj = dict(obj)
        if exact and obj.get('uiType')=='nav-logo' and obj.get('family')=='Georgia, serif':
            obj['family']='sans-serif'
        parent = obj.get('parentUid'); seen = set()
        while parent in design_sections and parent not in seen:
            seen.add(parent); parent = design_sections[parent]
        obj['parentUid'] = parent
        items.append(obj)
    frames = {o.get('uid') for o in items if o['kind'] == 'Frame' and o.get('uid')}
    if not exact and not any(o.get('parentUid') for o in items):
        items = sorted(items, key=lambda o: (o['sy'],o['sx']))
    has_main = any(o.get("templateNode") and o.get("semantic")=="main" and not o.get("hidden") for o in items)
    overlay_ids = {o.get("uid"): f"editorial-menu-{i}" for i,o in enumerate(items) if o.get("uiType")=="editorial-overlay"}
    subnav_slugs = {subnav_slug(o.get('caption')) for o in items if o.get('uiType')=='sticky-tab' and not o.get('hidden')} - {''}
    subnav_targets = {}
    for candidate in sorted(items,key=lambda o:o.get('sy',0)):
        if candidate.get('hidden') or candidate.get('uiType')=='sticky-tab': continue
        if candidate.get('kind') not in ('Frame','Text'): continue
        slug = subnav_slug(candidate.get('label') if candidate['kind']=='Frame' else candidate.get('caption'))
        if slug in subnav_slugs and slug not in subnav_targets: subnav_targets[slug]=candidate
    subnav_ids = {id(o):'section-'+slug for slug,o in subnav_targets.items()}
    has_toc = any(o.get('uiType')=='toc-rail' and not o.get('hidden') for o in items)
    toc_headings = sorted((o for o in items if has_toc and o['kind']=='Text' and o.get('semantic') in ('h2','h3') and o.get('caption','').strip() and not o.get('hidden') and not o.get('uiType')),key=lambda o:(o.get('sy',0),o.get('sx',0)))
    toc_ids = {id(o):subnav_ids.get(id(o),f'toc-heading-{i+1}') for i,o in enumerate(toc_headings)}

    text_uids = {o.get('uid') for o in items if o['kind']=='Text' and o.get('uid')}
    companion_layers = {}
    for o in items:
        if o.get('companionUid') in text_uids and o.get('uiType') in ('template-background','template-icon'):
            companion_layers.setdefault(o['companionUid'], {})[o['uiType']] = o
    page_id=str(design.get('pageId','page-1'))
    has_handoff=any(wire.spec(o) or proto.event_data(o).get('targetType')=='toast' for o in items)
    handoff_css=wire.CSS if has_handoff else ''
    handoff_script='<script>'+wire.RUNTIME+'</script>' if has_handoff else ''
    has_behaviour=any(behaviour.settings(o) or proto.event_data(o).get('targetType')=='state' for o in items)
    behaviour_css=behaviour.CSS if has_behaviour else ''
    behaviour_script=('<script>'+behaviour.RUNTIME.replace('DESIGN_WIDTH',str(width)).replace('DESIGN_HEIGHT',str(fold))+'</script>') if has_behaviour else ''
    responsive_rules=''.join(
        f'[data-anchor-id="{html.escape(page_id+"/"+str(o.get("uid")),quote=True)}"] {{ display:none !important; }}'
        for o in items if o.get('mobileHidden') and o.get('uid'))
    responsive_css=f'@media (max-width: 767px) {{ {responsive_rules} }}' if responsive_rules else ''
    viewport_attr=f' data-design-viewport="{fold}"' if exact and has_behaviour else ''

    roots = items if exact else [obj for obj in items if obj.get('parentUid') not in frames]
    if has_toc and not exact: roots.sort(key=lambda obj: obj.get('uiType')!='toc-rail')
    state = RenderState(exact=exact, width=width, height=height, items=items, id_map=id_map,
                        seen_section_ids=seen_section_ids, page_id=page_id, overlay_ids=overlay_ids,
                        subnav_ids=subnav_ids, toc_ids=toc_ids, toc_headings=toc_headings,
                        text_uids=text_uids, companion_layers=companion_layers,
                        has_behaviour=has_behaviour, has_handoff=has_handoff)
    parts = [emit_node(state, obj, set()) for obj in roots]
    notice = _licence_notices(items)
    fonts = _font_links(items)
    title = html.escape(title)
    page_tag = "div" if has_main and not exact else "main"
    page_class = "canvas-page" if exact else "page"
    canvas_open = '<div class="canvas-fit">' if exact else ''
    canvas_close = '</div>' if exact else ''
    canvas_css = _canvas_css(width, height) if exact else ''

    navigation_script = """<script>
(() => {
  const page=PAGE_ID;
  const motion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth';
  function arrive(anchor,behavior) {
    if(!anchor){ window.scrollTo({top:0,left:0,behavior});return; }
    const key=page+'/'+anchor;
    const target=[...document.querySelectorAll('[data-anchor-id]')].find(el=>el.dataset.anchorId===key && el.getClientRects().length);
    if(target) target.scrollIntoView({behavior,block:'start',inline:'nearest'});
  }
PROTOTYPE_RUNTIME
})();
</script>""".replace('PAGE_ID',_script_json(page_id)).replace('PROTOTYPE_RUNTIME',proto.runtime(navigation,page_urls))

    canvas_script = CANVAS_SCRIPT if exact else ''

    curve_script = CURVE_SCRIPT if any(o.get('textCurve') for o in items) else ''
    dropdown_script = DROPDOWN_SCRIPT if any(o.get('uiType') in ('dropdown-navbar','mega-navbar') for o in items) else ''
    editorial_script = EDITORIAL_SCRIPT if overlay_ids else ''
    command_script = COMMAND_SCRIPT if any(o.get('uiType')=='command-navbar' for o in items) else ''
    workspace_script = WORKSPACE_SCRIPT if any(o.get('uiType')=='workspace-topbar' for o in items) else ''
    subnav_script = SUBNAV_SCRIPT if any(o.get('uiType')=='sticky-subnav' for o in items) else ''
    mini_script = MINI_SCRIPT if any(o.get('uiType')=='mini-sidebar' for o in items) else ''
    hover_script = HOVER_SCRIPT if any(o.get('uiType')=='hover-rail' for o in items) else ''
    dual_script = DUAL_SCRIPT if any(o.get('uiType')=='dual-shell' for o in items) else ''
    drill_script = DRILL_SCRIPT if any(o.get('uiType')=='drill-sidebar' for o in items) else ''
    facet_script = FACET_SCRIPT if any(o.get('uiType')=='facet-sidebar' for o in items) else ''
    toc_script = TOC_SCRIPT if has_toc else ''
    offcanvas_script = OFFCANVAS_SCRIPT if any(o.get('uiType')=='offcanvas-shell' for o in items) else ''
    kit_script = KIT_SCRIPT if any(o.get('uiType')=='kit-toggle' for o in items) else ''
    return f'''<!doctype html>
{notice}<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>{fonts}
<style>
{_base_css(width, height, canvas_css, behaviour_css, responsive_css, handoff_css)}
</style>
{canvas_open}<{page_tag} class="{page_class}"{viewport_attr} aria-label="{title}">{''.join(parts)}</{page_tag}>{canvas_close}
{canvas_script}
{behaviour_script}
{handoff_script}
{navigation_script}
{dropdown_script}
{editorial_script}
{command_script}
{workspace_script}
{mini_script}
{hover_script}
{dual_script}
{drill_script}
{facet_script}
{offcanvas_script}
{kit_script}{curve_script}
{toc_script}
{subnav_script}
</html>'''
