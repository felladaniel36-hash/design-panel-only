from .render_node import RenderState, emit_node, subnav_slug
from . import prototype_actions as proto
from . import element_behaviour as behaviour
from . import wireframe_handoff as wire
from . import content_hash
from . import node_defaults
from .google_assets import font_variant, font_css_url
from .render_assets import (
    CANVAS_SCRIPT, CURVE_SCRIPT, DROPDOWN_SCRIPT, EDITORIAL_SCRIPT,
    COMMAND_SCRIPT, WORKSPACE_SCRIPT, SUBNAV_SCRIPT, MINI_SCRIPT,
    HOVER_SCRIPT, DUAL_SCRIPT, DRILL_SCRIPT, FACET_SCRIPT, TOC_SCRIPT,
    OFFCANVAS_SCRIPT, KIT_SCRIPT, _canvas_css, _base_css,
)
import html
import json
from pathlib import Path










def _script_json(value):
    return json.dumps(value,ensure_ascii=True).replace('<',r'\u003c')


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
