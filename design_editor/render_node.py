"""Per-node markup for one rendered page.

emit_node renders one canvas item (and its children) to HTML. Everything it reads
from the page lives on RenderState, so the function is pure given that state.
Its body is the former closure in export_design._render_page, moved verbatim with
captured names rewritten to ``state.<field>``; tests/golden/render_hashes.json
guards the output bytes.
"""
import html
import math
import re
from dataclasses import dataclass
from typing import Any

from . import element_behaviour as behaviour
from . import prototype_actions as proto
from . import wireframe_handoff as wire
from .asset_format import svg_icon
from .render_helpers import _content_id_attr, _template_svg, curved_text_svg, visual_transform
from .vector_geometry import read_vector, is_polygon, polygon_css, svg_path



@dataclass
class RenderState:
    """Page-level inputs and mutable counters for emit_node."""
    exact: Any = None
    width: Any = None
    height: Any = None
    items: Any = None
    id_map: Any = None
    seen_section_ids: Any = None
    page_id: Any = None
    overlay_ids: Any = None
    subnav_ids: Any = None
    toc_ids: Any = None
    toc_headings: Any = None
    text_uids: Any = None
    companion_layers: Any = None
    has_behaviour: Any = None
    has_handoff: Any = None
    emitted_main: bool = False
    text_paths: int = 0


def subnav_slug(value):
    return re.sub(r'[^a-z0-9]+','-',str(value or '').lower()).strip('-')


def color_value(value,fallback):
    return value if isinstance(value,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',value) else fallback


def navigation_attrs(state, obj, tag):
    uid=str(obj.get('uid',''))
    attrs=f' data-anchor-id="{html.escape(state.page_id+"/"+uid,quote=True)}"' if uid else ''
    if obj.get('label'):
        attrs+=f' data-label="{html.escape(str(obj["label"]),quote=True)}"'
    parent_uid=obj.get('companionUid') or obj.get('parentUid')
    if parent_uid:attrs+=f' data-parent-id="{html.escape(state.page_id+"/"+str(parent_uid),quote=True)}"'
    attrs+=behaviour.attributes(obj,state.width,state.height,state.has_behaviour or state.has_handoff)
    if state.has_handoff:
        attrs+=wire.attrs(obj)
        if obj.get('semantic')=='main':attrs+=' data-main-content'
    event=proto.event_data(obj)
    if not event:return attrs
    attrs+=proto.attributes(obj)
    if tag not in ('a','button','summary'):attrs+=' tabindex="0" role="link"'
    if obj.get('kind')!='Text' and obj.get('label') and obj.get('semantic')!='nav':
        attrs+=f' aria-label="{html.escape(str(obj["label"]),quote=True)}"'
    return attrs


def emit_node(state, obj, ancestors, parent_tag=""):
    if not state.exact and obj.get('companionUid') in state.text_uids and obj.get('uiType') in ('template-background','template-icon'):
        return ''
    layers = {} if state.exact else state.companion_layers.get(obj.get('uid'), {})
    background = layers.get('template-background')
    icon_layer = layers.get('template-icon')
    kind = obj['kind'].lower()
    def color(key, fallback):
        value = obj.get(key, '')
        return value if re.fullmatch(r'#[0-9a-fA-F]{6}', value) else fallback
    def number(key, default=0):
        return float(obj.get(key, default))
    tint = color('tint', '#6554db')
    secondary = color('secondary', '#20b7a0')
    style = ';'.join(f'--{key}:{number(key):.8f}' for key in ('sx', 'sy', 'sw', 'sh'))
    style += f';--ink:{tint};--pad:calc({int(obj["padding"]) // 4} * var(--space-unit))'
    fill = {'None': 'transparent', 'Linear': f'linear-gradient({number("direction",90)}deg,{tint},{secondary})', 'Radial': f'radial-gradient({tint},{secondary})'}.get(obj.get('fill'), tint)
    style += f';--fill:{fill};border-radius:{number("corner")}px;--base:{visual_transform(obj,state.width,state.height)};transform:var(--base)'
    sector = kind=='ellipse' and obj.get('ellipseMode') in ('Arc','Pie')
    if kind == 'ellipse' and not sector: style += ';border-radius:50%'
    caption_svg = ''
    if kind in ('polygon','star'):
        sides = max(3,min(24,int(number('sides',5))))
        count = sides * (2 if kind == 'star' else 1)
        points = ','.join(f'{50+r*math.sin(i*math.tau/count):.3f}% {50-r*math.cos(i*math.tau/count):.3f}%' for i in range(count) for r in [22.5 if kind == 'star' and i%2 else 50])
        if number('stroke'):
            svg_points = points.replace('%','')
            paint = 'none' if obj.get('fill') == 'None' else tint
            caption_svg = f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polygon points="{svg_points}" fill="{paint}" stroke="{color("outline", "#000000")}" stroke-width="{number("stroke")}" vector-effect="non-scaling-stroke"/></svg>'
            style += ';background:transparent'
        else:
            style += f';clip-path:polygon({points})'
    elif any(number(k) for k in ('clipT','clipR','clipB','clipL')):
        style += ';clip-path:inset(' + ' '.join(f'{100*number(k):.5f}%' for k in ('clipT','clipR','clipB','clipL')) + ')'
    elif number('crop'): style += f';clip-path:inset({number("crop")}%)'
    if number('stroke') and kind not in ('icon','path','curve','polygon','star'): style += f';border:{number("stroke")}px solid {color("outline", "#202637")}'
    if number('shadow'): style += f';box-shadow:0 {number("shadow")}px {number("shadow")}px #0004'
    if kind == 'text':
        family = re.sub(r'[^a-zA-Z0-9 ,_-]', '', obj.get('family','sans-serif')) or 'sans-serif'
        style += f';font-family:{family};font-size:{number("fontSize",16)}px;font-weight:{number("weight",400)};line-height:{number("leading",120)/100};text-align:{obj.get("alignment","Left").lower() if obj.get("alignment") in ("Left","Right","Center") else "left"}'
    if kind=='text':
        if obj.get('italic'): style+=';font-style:italic'
        if number('textTracking'): style+=f';letter-spacing:{number("textTracking")}px'
        if obj.get('autoText'): style+=';white-space:pre;overflow-wrap:normal'
        elif obj.get('paragraphText'): style+=';white-space:pre-wrap;overflow:hidden'
    if kind=='text' and number('textStroke')>0:
        style += f';-webkit-text-stroke:{number("textStroke")}px {color("outline","#000000")};paint-order:stroke fill'
    if number('duration') > 0:
        style += f';--end:translate({number("motionX")}px,{number("motionY")}px) rotate({number("motionAngle")}deg) scale({number("motionScale",100)/100});--end-opacity:{number("motionOpacity",100)/100};animation:object-motion {int(number("duration"))}ms ease both'
    caption = html.escape(obj['caption']) if kind == 'text' else caption_svg
    if kind=='text' and number('textCurve') and obj.get('semantic') not in ('input','table'):
        state.text_paths += 1
        caption=curved_text_svg(obj,state.width,state.height,f'live-curve-{state.text_paths}')
    preset=obj.get('motionPreset')
    if preset in ('fade','slide','pulse'):
        style += f';animation:preset-{preset} {int(max(50,number("duration",600)))}ms ease both'
    if kind == 'icon':
        try: caption = svg_icon(obj.get('assetSvg',''),tint,number('stroke',2))
        except (ValueError,SyntaxError): caption = ''
        name=html.escape(re.sub(r'[^a-z0-9_-]','',obj.get('assetName','')))
        provider='Google Material Symbol' if obj.get('assetProvider')=='google-material' else 'Saved SVG icon'
        caption=f'<!-- {provider}: {name} -->'+caption
    if kind == 'path':
        vector = read_vector(obj)
        simple = is_polygon(vector) and not number('stroke') and not any(number(k) for k in ('crop','clipT','clipR','clipB','clipL'))
        if simple:
            style += f';clip-path:{polygon_css(vector)};background:var(--fill)'
        elif vector['nodes']:
            closed = vector['closed']
            tint_svg = tint if closed and obj.get('fill') != 'None' else 'none'
            stroke = color('outline','#202637') if number('stroke') else tint
            caption = f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="{svg_path(vector)}" fill="{tint_svg}" stroke="{stroke}" stroke-width="{number("stroke")}" vector-effect="non-scaling-stroke"/></svg>'
    if sector:
        start=number('arcStart')
        sweep=max(-359.99,min(359.99,number('arcSweep',90)))
        a,b=math.radians(start),math.radians(start+sweep)
        x,y=50+50*math.cos(a),50+50*math.sin(a)
        tx,ty=50+50*math.cos(b),50+50*math.sin(b)
        path=f'M{x:.6f} {y:.6f} A50 50 0 {int(abs(sweep)>180)} {int(sweep>0)} {tx:.6f} {ty:.6f}'
        pie=obj.get('ellipseMode')=='Pie'
        if pie: path+=' L50 50 Z'
        paint=tint if pie and obj.get('fill')!='None' else 'none'
        outline=color('outline','#000000') if number('stroke') else 'none'
        style+=';background:transparent;border:0;border-radius:0'
        caption=f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" style="width:100%;height:100%;overflow:visible"><path d="{path}" fill="{paint}" stroke="{outline}" stroke-width="{number("stroke")}" vector-effect="non-scaling-stroke"/></svg>'
    if kind == 'curve':
        c = min(100,max(0,number('curve',50)))
        caption = f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M0 100 C{c} 0 {100-c} 0 100 100 Z" fill="none" stroke="{color("outline", "#000000")}" stroke-width="{number("stroke")}" /></svg>'
    tag = 'section' if kind == 'section' else 'div'
    uid = obj.get('uid')
    if obj.get('hidden') or (state.exact and obj.get('canvasHidden')) or (uid and uid in ancestors):
        return ''
    semantic = obj.get('semantic')
    attrs = ''
    is_template = bool(obj.get('templateNode'))
    if kind == 'text' and semantic in ('h1','h2','h3','p','span','button','summary','a'):
        tag = 'li' if parent_tag == 'ul' and obj.get('uiType')!='dropdown-item' else semantic
        if tag == 'button': attrs = ' type="button"'
        elif tag == 'a':
            attrs = ' href="#"'
            if obj.get('uiType') == 'nav-logo': attrs += ' aria-label="'+html.escape(obj.get('caption','Brand'),quote=True)+' home"'
    if is_template and kind=='text':
        ui_fill = color('uiFill','')
        if background is not None:
            ui_fill = '' if background.get('hidden') or background.get('fill')=='None' else background.get('tint','')
            if not re.fullmatch(r'#[0-9a-fA-F]{6}',ui_fill): ui_fill=''
            if not background.get('hidden'):
                stroke_color = background.get('outline','#64748b')
                if not re.fullmatch(r'#[0-9a-fA-F]{6}',stroke_color): stroke_color='#64748b'
                style += f';border-radius:{float(background.get("corner",0))}px;border:{float(background.get("stroke",0))}px solid {stroke_color}'
        if ui_fill: style += f';--ui-fill:{ui_fill}'
        if semantic=='input':
            tag='div'
            label=html.escape(obj.get('uiLabel','Control'),quote=True)
            typ=obj.get('uiType','text')
            if typ=='textarea': caption=f'<textarea aria-label="{label}" placeholder="Write a message…"></textarea>'
            elif typ=='select': caption=f'<select aria-label="{label}"><option>Choose an option</option><option>Option A</option><option>Option B</option></select>'
            else:
                placeholder=f' placeholder="{html.escape(obj.get("caption", ""),quote=True)}"' if typ=='search' else ''
                allowed={'email','text','checkbox','radio','range','date','file','search'}
                role=' role="switch"' if typ=='switch' else ''
                typ='checkbox' if typ=='switch' else typ if typ in allowed else 'text'
                caption=f'<input type="{typ}" aria-label="{label}"{role}{placeholder}>'
        elif semantic=='table':
            tag='div'
            caption='<table><caption>Example orders</caption><thead><tr><th scope="col">Order</th><th scope="col">Customer</th><th scope="col">Status</th></tr></thead><tbody><tr><td>#1042</td><td>Avery</td><td>Paid</td></tr><tr><td>#1041</td><td>Sam</td><td>Pending</td></tr><tr><td>#1040</td><td>Morgan</td><td>Paid</td></tr></tbody></table>'

    media=proto.video(obj)
    field=wire.field_markup(obj,state.page_id)
    if media or field:
        tag='div';attrs='';caption=field or media
    if state.exact:
        # Canvas coordinates are page-global, including children and companion layers.
        # Keep the original list order for overlap/stacking and omit layout-only wrappers.
        style += ';'+';'.join(f'{prop}:{number(key)*scale:.8f}px' for prop,key,scale in
                              (('left','sx',state.width),('top','sy',state.height),('width','sw',state.width),('height','sh',state.height)))
        if kind=='text':
            ui = str(obj.get('uiType',''))
            pad=1 if ui.startswith('kit-') else 8 if obj.get('uiFill') else number('padding')
            left=number('iconInset') if obj.get('iconSide')=='start' else pad
            right=number('iconInset') if obj.get('iconSide')=='end' else pad
            if number('textCurve') and semantic not in ('input','table'):left=right=pad=0
            style+=f';padding:{pad}px {right}px {pad}px {left}px;border:0'
            if obj.get('uiFill'):style+=';background:var(--ui-fill)'
            if obj.get('autoText') or number('textCurve'):style+=';overflow:visible'
            elif semantic not in ('input','table'):style+=';white-space:pre-wrap'
            if (obj.get('uiFill') or (is_template and ui)) and not number('textCurve') and semantic not in ('input','table'):
                style+=';align-content:center'
        elif kind=='frame' and semantic in ('section','nav','article','aside','header','footer','form'):
            tag=semantic
        attrs+=f' data-layer="{html.escape(str(uid or ""),quote=True)}"'
        attrs+=navigation_attrs(state, obj,tag)
        return f'<{tag} class="object canvas-item {kind}" style="{html.escape(style,quote=True)}"{attrs}{_content_id_attr(uid, state.id_map, attrs, state.seen_section_ids)}>{caption}</{tag}>'

    if kind == 'frame':
        tag = semantic if semantic in ('section','nav','article','aside','div','header','footer','main','form','details','ul','dialog') else 'div'
        if tag=='main':
            if state.emitted_main: tag='section'
            else: state.emitted_main=True;attrs=' id="main-content"'
        if tag=='nav': attrs=' aria-label="'+html.escape(obj.get('uiLabel') or 'Primary navigation',quote=True)+'"'
        elif tag=='dialog':
            if obj.get('uiType')=='offcanvas-drawer':
                attrs=f' id="offcanvas-{next(i for i,o in enumerate(state.items) if o is obj)}" aria-label="{html.escape(obj.get("uiLabel") or "Workspace menu",quote=True)}"'
            elif obj.get('uiType')=='editorial-overlay':
                attrs=f' id="{state.overlay_ids[uid]}" aria-label="Studio navigation"'
            else: attrs=' open aria-label="Example dialog"'
        elif tag=='details' and obj.get('uiType')!='tree-branch-closed': attrs=' open'
        if semantic in ('alert','status'): attrs=f' role="{semantic}"'
        flow = {'Row':'row','Column':'column','Grid':'grid'}
        desktop = flow.get(obj.get('flow'), 'column')
        mobile_flow = flow.get(obj.get('mobileFlow'),desktop)
        for prefix, mode in [('desktop',desktop),('mobile',mobile_flow)]:
            style += f';--{prefix}-display:{"grid" if mode == "grid" else "flex"};--{prefix}-direction:{mode if mode != "grid" else "row"};--{prefix}-tracks:repeat({max(1,min(12,int(number("columns",3))))},minmax(0,1fr))'
        style += f';--gap:calc({max(0,int(number("gap",8))//4)} * var(--space-unit))'
        mobile_gap = max(0, int(number("mobileGap", 0)) // 4)
        if mobile_gap:
            style += f';--mobile-gap:calc({mobile_gap} * var(--space-unit))'
        if uid:
            children = [child for child in state.items if child.get('parentUid') == uid]
            if obj.get('uiType') in ('dropdown-navbar','mega-navbar'):
                content=[]
                panel=''.join(emit_node(state, c, ancestors | {uid}, tag) for c in children if c.get('uiType') in ('dropdown-panel','mega-panel'))
                for c in children:
                    role=c.get('uiType')
                    if role in ('dropdown-panel','mega-panel'): continue
                    markup=emit_node(state, c, ancestors | {uid}, tag)
                    if role in ('dropdown-trigger','mega-trigger') and markup: markup=f'<details class="nav-disclosure">{markup}{panel}</details>'
                    content.append(markup)
                caption=''.join(content)
            elif obj.get('uiType')=='split-navbar':
                def slot(roles):
                    return ''.join(emit_node(state, child, ancestors | {uid}, tag) for child in children if child.get('uiType') in roles)
                caption = ('<div class="nav-start">'+slot({'nav-left'})+'</div>'
                           '<div class="nav-center">'+slot({'nav-logo'})+'</div>'
                           '<div class="nav-end">'+slot({'nav-right','nav-action'})+'</div>'
                           + slot({child.get('uiType') for child in children} - {'nav-left','nav-logo','nav-right','nav-action'}))
            else:
                caption = ''.join(emit_node(state, child, ancestors | {uid}, tag) for child in children)
    classes = f'object {kind}' + (' template-node' if is_template else '')
    role = obj.get('uiType')
    if tag=='button' and role in ('kit-filled','kit-outline','kit-tonal','kit-ghost','kit-text','kit-elevated','kit-danger','kit-toggle','kit-disabled','kit-busy'):
        classes += ' kit-button '+role
        style += f';--kit-height:{max(24,number("sh")*state.height):.3f}px;--kit-width:{max(24,number("sw")*state.width):.3f}px'
        if obj.get('uiLabel'): attrs += ' aria-label="'+html.escape(obj['uiLabel'],quote=True)+'"'
        if role=='kit-toggle': attrs += ' aria-pressed="false"'
        if role in ('kit-disabled','kit-busy'): attrs += ' disabled'
        if role=='kit-busy': attrs += ' aria-busy="true"'
    if role in ('offcanvas-shell','offcanvas-trigger','offcanvas-drawer','offcanvas-brand','offcanvas-close','offcanvas-links','offcanvas-current','offcanvas-link'): classes += ' '+role
    if role=='offcanvas-trigger' and tag=='button': attrs += ' aria-haspopup="dialog" aria-expanded="false"'
    if role=='offcanvas-close' and tag=='button': attrs += ' aria-label="Close menu" autofocus'
    if role=='offcanvas-current' and tag=='a': attrs += ' aria-current="page"'
    if role in ('toc-rail','toc-title','toc-links','toc-active','toc-sub','toc-link'): classes += ' '+role
    if role in ('toc-guide','toc-marker','toc-title'): return ''
    if role=='toc-rail' and tag=='aside':
        title=next((o.get('caption') for o in state.items if o.get('parentUid')==uid and o.get('uiType')=='toc-title' and not o.get('hidden')),None) or 'On this page'
        attrs += f' aria-label="{html.escape(title,quote=True)}"'
        caption=f'<details class="toc-disclosure" open><summary>{html.escape(title)}</summary>{caption}</details>'
    if role=='toc-links' and state.toc_headings:
        caption=''.join(f'<a class="toc-link{" toc-sub" if h.get("semantic")=="h3" else ""}" href="#{state.toc_ids[id(h)]}">{html.escape(h["caption"])}</a>' for h in state.toc_headings)
    if role in ('toc-active','toc-sub','toc-link') and tag=='a':
        slug=subnav_slug(obj.get('caption'))
        attrs=f' href="#section-{slug}"'
    if id(obj) in state.toc_ids and id(obj) not in state.subnav_ids:
        attrs += f' id="{state.toc_ids[id(obj)]}" data-toc-target'
    if role in ('facet-sidebar','facet-heading','facet-clear','facet-group','facet-summary','facet-min','facet-max','facet-range','facet-brand','facet-extra','facet-swatch','facet-stock'): classes += ' '+role
    if role=='facet-sidebar' and tag=='aside':
        attrs += ' aria-label="Catalog filters"'
        caption = '<div class="facet-chips" aria-label="Active filters" hidden></div>'+caption+'<output class="facet-status" role="status"></output>'
    if role=='facet-group':
        extra = re.findall(r'<label class="facet-brand-row facet-extra-row"[^>]*>.*?</label>',caption,re.S)
        if extra:
            for row in extra: caption=caption.replace(row,'',1)
            caption += '<details class="facet-more"><summary>Show more brands</summary>'+''.join(extra)+'</details>'
    if role in ('facet-min','facet-max'):
        name = 'min' if role=='facet-min' else 'max'
        val = 0 if name=='min' else 500
        caption = f'<label><span>{"Min" if name=="min" else "Max"} ($)</span><input type="number" data-price="{name}" min="0" max="500" value="{val}"></label>'
    if role=='facet-range':
        tag='div'
        caption = ('<label>Minimum price slider<input type="range" data-price="min" min="0" max="500" value="0"></label>'
                   '<label>Maximum price slider<input type="range" data-price="max" min="0" max="500" value="500"></label>')
    if role in ('facet-brand','facet-extra'):
        value=html.escape(obj['caption'],quote=True)
        count=html.escape(obj.get('uiLabel',''))
        extra_class=' facet-extra-row' if role=='facet-extra' else ''
        return f'<label class="facet-brand-row{extra_class}"><input type="checkbox" data-facet="brand" value="{value}"><span>{caption}</span><span class="facet-count">{count}</span></label>'
    if role=='facet-stock':
        return f'<label class="facet-brand-row"><input type="checkbox" role="switch" data-facet="stock"><span>{caption}</span></label>'
    if role=='facet-swatch' and tag=='button':
        attrs += f' data-facet="color" value="{html.escape(obj["caption"],quote=True)}" aria-pressed="false" aria-label="{html.escape(obj["caption"],quote=True)}"'
        caption = ''
    if role in ('drill-sidebar','drill-panel','drill-title','drill-link','drill-next','drill-back'): classes += ' '+role
    if role=='drill-sidebar' and tag=='aside':
        attrs += ' aria-label="Settings sidebar"'
        caption = f'<div class="drill-track">{caption}</div>'
    if role=='drill-panel':
        key=html.escape(obj.get('uiLabel',''),quote=True)
        attrs=f' data-drill-panel="{key}" aria-label="{key.capitalize()} navigation"'
        if key!='settings': attrs += ' inert aria-hidden="true"'
    if role in ('drill-next','drill-back') and tag=='button':
        attrs += f' data-drill-target="{html.escape(obj.get("uiLabel",""),quote=True)}"'
    if role=='drill-title': attrs += ' tabindex="-1"'
    if role in ('dual-shell','dual-primary','dual-module','dual-avatar','dual-secondary','dual-heading','dual-toggle','dual-links','dual-group','dual-current','dual-link'): classes += ' '+role
    if role=='dual-shell' and tag=='aside': attrs += ' aria-label="Workspace panels"'
    if role=='dual-module' and tag=='button':
        module=obj.get('uiLabel','Module')
        attrs += f' aria-label="{html.escape(module,quote=True)}" aria-pressed="{str(module=="Home").lower()}" title="{html.escape(module,quote=True)}"'
    if role=='dual-toggle' and tag=='button': attrs += ' aria-label="Collapse contextual panel" aria-expanded="true"'
    if role=='dual-current' and tag=='a': attrs += ' aria-current="page"'
    if role=='dual-primary': caption += '<button class="dual-reopen" type="button" aria-label="Expand contextual panel" aria-expanded="false">'+_template_svg('chevron-right','#ffffff')+'</button>'
    if role=='dual-secondary': attrs += f' id="dual-panel-{next(i for i,o in enumerate(state.items) if o is obj)}"'
    if role=='dual-heading': attrs += ' aria-live="polite"'
    if role=='tree-guide': return ''
    if role in ('tree-sidebar','tree-nav','tree-title','tree-link','tree-active','tree-branch','tree-branch-closed','tree-folder','tree-children'): classes += ' '+role
    if role=='tree-sidebar' and tag=='aside': attrs += ' aria-label="Documentation sidebar"'
    if role=='tree-active' and tag=='a': attrs += ' aria-current="page"'
    if role in ('hover-rail','hover-header','hover-brand','hover-nav','hover-active','hover-link','hover-pin'): classes += ' '+role
    if role=='hover-rail' and tag=='aside': attrs += ' aria-label="Pulse Cloud sidebar"'
    if role=='hover-active' and tag=='a': attrs += ' aria-current="page"'
    if role=='hover-pin' and tag=='button': attrs += ' aria-label="Pin sidebar open" aria-pressed="false" title="Pin sidebar open"'
    if role in ('hover-brand','hover-active','hover-link','hover-pin') and obj.get('uiLabel') and not obj.get('iconSide'):
        caption = '<span class="hover-icon" aria-hidden="true">'+html.escape(obj['uiLabel'])+'</span><span class="hover-label">'+caption+'</span>'
    if role in ('inset-sidebar','inset-brand','inset-nav','inset-active','inset-link','inset-user'): classes += ' '+role
    if role=='inset-sidebar' and tag=='aside': attrs += ' aria-label="Nova AI sidebar"'
    if role=='inset-active' and tag=='a': attrs += ' aria-current="page"'
    if role in ('inset-brand','inset-link','inset-active','inset-user') and obj.get('uiLabel') and not obj.get('iconSide'):
        caption = '<span class="inset-icon" aria-hidden="true">'+html.escape(obj['uiLabel'])+'</span><span>'+caption+'</span>'
    if role in ('mini-sidebar','mini-header','mini-brand','mini-toggle','mini-nav','mini-link','mini-active'): classes += ' '+role
    if role=='mini-sidebar' and tag=='aside': attrs += ' aria-label="Acme sidebar"'
    if role=='mini-nav' and uid:
        attrs += f' id="mini-nav-{next(i for i,o in enumerate(state.items) if o is obj)}"'
    if role=='mini-toggle' and tag=='button': attrs += ' aria-label="Collapse sidebar" aria-expanded="true"'
    if role in ('mini-link','mini-active') and tag=='a':
        attrs += ' data-tooltip="'+html.escape(obj['caption'],quote=True)+'"'
        if role=='mini-active': attrs += ' aria-current="page"'
    if role in ('mini-brand','mini-link','mini-active') and obj.get('uiLabel') and not obj.get('iconSide'):
        caption = '<span class="mini-icon" aria-hidden="true">'+html.escape(obj['uiLabel'])+'</span><span class="mini-label">'+caption+'</span>'
    if role in ('dock-sidebar','dock-brand','dock-nav','dock-group','dock-link','dock-active','dock-footer','dock-user'): classes += ' '+role
    if role=='dock-sidebar' and tag=='aside': attrs += ' aria-label="'+html.escape(obj.get('uiLabel') or 'Workspace sidebar',quote=True)+'"'
    if role=='dock-active' and tag=='a': attrs += ' aria-current="page"'
    if role in ('dock-brand','dock-link','dock-active','dock-user') and obj.get('uiLabel') and not obj.get('iconSide'):
        caption = '<span class="dock-icon" aria-hidden="true">'+html.escape(obj['uiLabel'])+'</span><span>'+caption+'</span>'
    if role in ('sidebar-template','sidebar-brand','sidebar-links','sidebar-group','sidebar-current','sidebar-link'): classes += ' '+role
    if role=='sidebar-template' and tag=='aside': attrs += ' aria-label="Workspace sidebar"'
    if role=='sidebar-current' and tag=='a': attrs += ' aria-current="page"'
    if role in ('sticky-subnav','sticky-tab','sticky-track','sticky-progress'): classes += ' '+role
    if role=='sticky-subnav':
        caption = '<div class="sticky-tab-row">'+caption+'</div><div class="sticky-progress-rail" aria-hidden="true"><div class="sticky-progress-fill"></div></div>'
    elif role in ('sticky-track','sticky-progress'):
        return ''
    elif role=='sticky-tab' and tag=='a':
        anchor = subnav_slug(obj.get('caption'))
        attrs = f' href="#section-{anchor}"'
    if id(obj) in state.subnav_ids:
        attrs += f' id="{state.subnav_ids[id(obj)]}" data-subnav-target'
    if role in ('workspace-topbar','workspace-toggle','workspace-crumbs','workspace-share','workspace-avatar','crumb-root','crumb-folder','crumb-current'): classes += ' '+role
    if tag=='span' and role=='crumb-current': attrs += ' aria-current="page"'
    if tag=='button' and role=='workspace-toggle': attrs += ' aria-label="Toggle workspace sidebar" aria-haspopup="dialog" aria-expanded="false"'
    if tag=='header' and role=='workspace-topbar':
        drawer_id = f'workspace-drawer-{next(i for i,o in enumerate(state.items) if o is obj)}'
        caption += (f'<dialog class="workspace-drawer" id="{drawer_id}" aria-label="Workspace sidebar">'
                    '<form method="dialog"><button autofocus aria-label="Close sidebar">'+_template_svg('x')+'</button></form>'
                    '<nav aria-label="Workspace"><a href="#workspace">Workspace</a><a href="#design-system">Design System</a></nav></dialog>'
                    '<output class="workspace-status" role="status"></output>')
    if role in ('command-navbar','command-brand','command-trigger','command-bell','command-avatar'): classes += ' '+role
    if tag=='button' and role=='command-trigger':
        attrs += ' aria-haspopup="dialog" aria-expanded="false" aria-keyshortcuts="Control+K Meta+K"'
        caption = '<span>'+caption+'</span><kbd aria-hidden="true">Ctrl K</kbd>'
    if tag=='header' and role=='command-navbar':
        palette_id = f'command-palette-{next(i for i,o in enumerate(state.items) if o is obj)}'
        caption += (f'<dialog class="command-palette" id="{palette_id}" aria-label="Command search">'
            '<div class="command-find"><input type="search" autofocus aria-label="Search commands" placeholder="Type a command…">'
            '<form method="dialog"><button aria-label="Close command search">Esc</button></form></div>'
            '<div class="command-results"><section><h2>Pages</h2><a href="#docs">Documentation</a><a href="#projects">Projects</a></section>'
            '<section><h2>Recent</h2><a href="#design-system">Design system</a><a href="#launch-plan">Launch plan</a></section>'
            '<section><h2>Actions</h2><button type="button" data-command="theme">Switch palette theme</button></section></div>'
            '<p class="command-empty" role="status" hidden>No matching commands.</p></dialog>')
    if role in ('editorial-top','editorial-brand','editorial-trigger','editorial-overlay','editorial-close','editorial-grid','editorial-links','editorial-destination','editorial-meta','editorial-kicker','editorial-email','editorial-social'): classes += ' '+role
    if tag=='button' and role=='editorial-trigger':
        menu = next((state.overlay_ids[o['uid']] for o in state.items if o.get('parentUid')==obj.get('parentUid') and o.get('uid') in state.overlay_ids and not o.get('hidden')), '')
        if menu: attrs += f' aria-haspopup="dialog" aria-expanded="false" aria-controls="{menu}"'
    elif tag=='button' and role=='editorial-close':
        attrs += ' autofocus aria-label="Close menu"'
    elif tag=='a' and role=='editorial-email' and re.fullmatch(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}',obj['caption']):
        attrs = f' href="mailto:{html.escape(obj["caption"],quote=True)}"'
    if role in ('mega-navbar','mega-brand','mega-link','mega-trigger','mega-panel','mega-col','mega-featured','mega-heading','mega-item','mega-eyebrow','mega-description'): classes += ' '+role
    if role in ('dropdown-navbar','dropdown-brand','dropdown-link','dropdown-trigger','dropdown-panel','dropdown-item'): classes += ' '+role
    if role in ('trigger-bar','trigger-brand','trigger-button'): classes += ' '+role
    if tag=='button' and role=='trigger-button':
        attrs += ''' aria-haspopup="dialog" onclick="const menu=this.closest('.trigger-bar')?.querySelector('dialog');if(menu&&!menu.open) menu.showModal()"'''
        if not obj.get('iconSide'): caption += _template_svg('menu')
    if tag=='header' and role=='trigger-bar':
        caption += (
            '<dialog class="trigger-overlay" aria-label="Site menu">'
            '<form method="dialog"><button autofocus aria-label="Close menu">Close '+_template_svg('x','#f8fafc')+'</button></form>'
            '<nav aria-label="Main menu"><a href="#work">Work</a><a href="#studio">Studio</a>'
            '<a href="#journal">Journal</a><a href="#contact">Contact</a></nav></dialog>'
        )
    if tag=='button' and role=='promo-dismiss':
        attrs += ''' aria-label="Dismiss announcement" onclick="const header=this.closest('.promo-header');this.parentElement.hidden=true;header.classList.add('promo-dismissed');header.querySelector('.promo-brand')?.focus()"'''
    if role in ('promo-header','promo-strip','promo-copy','promo-link','promo-dismiss','promo-main','promo-brand','promo-nav','promo-cart'): classes += ' '+role
    if role in ('split-navbar','nav-logo','nav-left','nav-right','nav-action','floating-pill-nav','pill-brand','pill-link','pill-action','double-navbar','double-top','double-bottom','double-brand','double-link','double-overflow'): classes += ' '+role
    if icon_layer and not icon_layer.get('hidden'):
        try:
            svg=svg_icon(icon_layer.get('assetSvg',''),color_value(icon_layer.get('tint'),tint),float(icon_layer.get('stroke',2)))
        except (ValueError,SyntaxError,TypeError): svg=''
        if svg:
            side=obj.get('iconSide','start')
            width_px=max(1,float(icon_layer.get('sw',.0139))*state.width)
            height_px=max(1,float(icon_layer.get('sh',.025))*state.height)
            # The native control keeps its semantics, but separately edited
            # companion icons retain their own orientation within it.
            icon_style = f'--icon-width:{width_px:.3f}px;--icon-height:{height_px:.3f}px'
            if any(icon_layer.get(k) for k in ('angle','skew','skewY','flipX','flipY')):
                icon_style += ';transform:'+visual_transform(icon_layer,state.width,state.height)
            ico=f'<span class="template-lucide" aria-hidden="true" style="{icon_style}">{svg}</span>'
            classes += ' with-lucide'
            if role=='kit-busy': classes+=' lucide-busy'
            if role=='command-bell': attrs+=' role="img" aria-label="Notifications"'
            hide_label= ' fold-label' if role in ('mini-brand','mini-link','mini-active','hover-brand','hover-link','hover-active','hover-pin') else ''
            label=f'<span class="template-control-label{hide_label}">{caption}</span>' if caption else ''
            caption=label+ico if side=='end' else ico+label
    if media or field:tag='div';attrs='';caption=field or media
    attrs+=navigation_attrs(state, obj,tag)
    attrs+=_content_id_attr(uid, state.id_map, attrs, state.seen_section_ids)
    markup = f'<{tag} class="{html.escape(classes)}" style="{html.escape(style,quote=True)}"{attrs}>{caption}</{tag}>'
    if role in ('crumb-root','crumb-folder'):
        separator='<span class="crumb-separator" aria-hidden="true">/</span>'
        if role=='crumb-folder':
            return f'<span class="crumb-piece crumb-middle">{markup}{separator}</span><details class="crumb-overflow"><summary aria-label="Show hidden breadcrumb">{_template_svg("ellipsis")}</summary>{markup}</details><span class="crumb-compact-separator crumb-separator" aria-hidden="true">/</span>'
        return f'<span class="crumb-piece">{markup}{separator}</span>'
    return f'<li>{markup}</li>' if role=='dropdown-item' and parent_tag=='ul' else markup
