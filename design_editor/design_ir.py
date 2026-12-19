"""Normalized Intermediate Representation for exported designs (build stage 5).

Pure functions convert the project scene graph — nodes, responsive
desktop/mobile rules, spatial behaviour and permanent vector paths — into one
normalized IR that the stack exporters consume:

- every item carries both canvas pixel coordinates and normalized ratios
  (``x / W_ref``, ``width / W_ref``, column span and aspect ratio) so desktop
  and mobile views stay mathematically aligned;
- vector paths keep their geometry as ``M / L / C / Q / Z`` path data in
  normalized local space with the ``viewBox`` computed for export;
- the 12-column grid math lives here (``w_col = (W - 2P - (C-1)G) / C``).

Only the standard library is used.
"""
import re

from .vector_geometry import read_vector, is_polygon, polygon_css, svg_path
from . import prototype_actions as proto
from . import element_behaviour as behaviour
from . import wireframe_handoff as wire
from . import stack_registry
from . import node_defaults

# Reference grid defaults: 1440px desktop viewport, 12 columns, 80px side
# padding, 32px gutters. Narrow viewports use their own tracks so the column
# math stays positive and meaningful (a 390px artboard cannot fit 11×32px
# gutters plus 80px side padding).
COLUMNS = 12
GUTTER = 32
SIDE_PADDING = 80


def grid_params(ref_width=1440):
    """Viewport-aware grid tracks.

    Returns ``{columns, gutter, padding, columnWidth}`` with a strictly positive
    ``columnWidth``. The desktop reference is 12/32/80; tablet 8/24/32; phone
    4/12–16/16–24. A final clamp guarantees positive tracks even for unusual
    widths, so a manifest can never publish a negative column width.
    """
    ref_width = max(1.0, float(ref_width))
    if ref_width <= 480:
        columns = 4
        gutter = 12.0 if ref_width <= 360 else 16.0
        padding = 16.0 if ref_width <= 360 else 24.0
    elif ref_width <= 1024:
        columns, gutter, padding = 8, 24.0, 32.0
    else:
        columns, gutter, padding = COLUMNS, float(GUTTER), float(SIDE_PADDING)
    column_width = (ref_width - 2 * padding - (columns - 1) * gutter) / columns
    if column_width <= 0:
        padding = max(8.0, ref_width * 0.04)
        gutter = max(8.0, ref_width * 0.03)
        columns = 4
        column_width = max(1.0, (ref_width - 2 * padding - (columns - 1) * gutter) / columns)
    return {'columns': columns, 'gutter': gutter, 'padding': padding,
            'columnWidth': round(column_width, 2)}


def column_width(ref_width=1440, columns=None, gutter=None, padding=None):
    """Single column width, viewport-aware unless every track is overridden."""
    params = grid_params(ref_width)
    columns = params['columns'] if columns is None else columns
    gutter = params['gutter'] if gutter is None else gutter
    padding = params['padding'] if padding is None else padding
    width = (ref_width - 2 * padding - (columns - 1) * gutter) / columns
    return width if width > 0 else params['columnWidth']


def column_span(x, w, ref_width=1440, params=None):
    """Grid tracks an item covers: 1-based start column and span."""
    params = params or grid_params(ref_width)
    columns = params['columns']
    gutter = params['gutter']
    padding = params['padding']
    col = column_width(ref_width, columns, gutter, padding)
    step = col + gutter
    start = int(round((x - padding) / step)) + 1 if step else 1
    start = max(1, min(columns, start))
    span = int(round((w + gutter) / step)) if step else 1
    span = max(1, min(columns - start + 1, span))
    return start, span


def item_box(node, page_w, page_h, ref_width=1440, params=None):
    """Pixel box, normalized ratios, grid tracks and aspect ratio for one node."""
    x = float(node.get('sx', 0)) * page_w
    y = float(node.get('sy', 0)) * page_h
    w = float(node.get('sw', 0)) * page_w
    h = float(node.get('sh', 0)) * page_h
    start, span = column_span(x, w, ref_width=max(ref_width, 1.0), params=params)
    return {
        'x': round(x, 1), 'y': round(y, 1), 'w': round(w, 1), 'h': round(h, 1),
        'normalized': {
            'x': round(float(node.get('sx', 0)), 6), 'y': round(float(node.get('sy', 0)), 6),
            'w': round(float(node.get('sw', 0)), 6), 'h': round(float(node.get('sh', 0)), 6),
        },
        'column': {'start': start, 'span': span},
        'aspect': round(w / h, 4) if h else None,
    }


def motion(node):
    """Entrance-motion record ``{'preset', 'duration'}`` or ``None``."""
    preset = node.get('motionPreset')
    if not preset:
        return None
    try:
        duration = max(0, min(10000, int(float(node.get('duration', 600)))))
    except (ValueError, TypeError):
        duration = 600
    return {'preset': preset, 'duration': duration}


def visibility(node):
    """Non-default visibility record (``{'hidden'}`` / ``{'canvasHidden'}``) or ``None``."""
    if node.get('hidden'):
        return {'hidden': True}
    if node.get('canvasHidden'):
        return {'canvasHidden': True}
    return None


def responsive(node):
    """Non-default responsive rules (flow, mobile flow/gap/visibility) or ``None``."""
    record = {}
    if node.get('flow') and node['flow'] != 'Column':
        record['flow'] = node['flow']
    if node.get('mobileFlow') and node['mobileFlow'] != 'Inherit':
        record['mobileFlow'] = node['mobileFlow']
    if node.get('mobileGap'):
        try:
            record['mobileGap'] = max(0, int(float(node.get('mobileGap', 0))))
        except (TypeError, ValueError):
            pass
    if node.get('mobileHidden'):
        record['mobileHidden'] = True
    return record or None


def item_geometry(node):
    """Permanent geometry record: rectangles and vector paths in local space.

    Path vertices are stored normalized (u, v in [0, 1]) relative to the
    shape's bounding box; the browser ``viewBox`` and ``d`` string are computed
    at export time from that record, so a manipulated shape never resets to an
    unedited box.
    """
    kind = node.get('kind', '')
    plain_curve = False
    if kind == 'Curve':
        try:
            plain_curve = not read_vector(node).get('nodes')
        except (ValueError, TypeError, KeyError):
            pass
    if plain_curve:
        try:
            c = min(100, max(0, float(node.get('curve', 50))))
        except (ValueError, TypeError):
            c = 50
        return {'type': 'vector', 'closed': True, 'isPolygon': False,
                'points': [{'x': 0, 'y': 1, 'in': None, 'out': {'x': c / 100, 'y': 0}},
                           {'x': 1, 'y': 1, 'in': {'x': (100-c) / 100, 'y': 0}, 'out': None}],
                'viewBox': '0 0 100 100',
                'd': f'M0 100 C{c:g} 0 {100-c:g} 0 100 100 Z', 'clipPath': ''}
    if kind in ('Path', 'Curve') or (node.get('points') and kind not in ('Polygon', 'Star')):
        try:
            vector = read_vector(node)
        except (ValueError, TypeError, KeyError):
            return {'type': 'rect'}
        if not vector.get('nodes'):
            return {'type': 'rect'}
        return {
            'type': 'vector',
            'closed': bool(vector.get('closed')),
            'isPolygon': is_polygon(vector),
            'points': [{'x': round(n['x'], 6), 'y': round(n['y'], 6),
                        'in': {k: round(v, 6) for k, v in (n.get('incoming') or {}).items()} or None,
                        'out': {k: round(v, 6) for k, v in (n.get('outgoing') or {}).items()} or None}
                       for n in vector['nodes']],
            'viewBox': '0 0 100 100',
            'd': svg_path(vector),
            'clipPath': polygon_css(vector) if is_polygon(vector) else '',
        }
    if kind in ('Polygon', 'Star'):
        return {'type': 'polygon', 'sides': max(3, min(24, int(float(node.get('sides', 5) or 5))))}
    if kind == 'Ellipse':
        return {'type': 'ellipse', 'mode': node.get('ellipseMode', 'Standard')}
    return {'type': 'rect', 'radius': round(float(node.get('corner', 0) or 0), 2)}


def normalize_pages(design):
    """The saved page collection, with defaults for single-page/legacy input."""
    pages = design.get('pages') or []
    if not pages:
        pages = [{'id': 'page-1', 'name': 'Page 1', 'nodes': design.get('items') or [],
                  'height': design.get('height') or 0}]
    return [{'id': str(p.get('id') or f'page-{i + 1}'),
             'name': str(p.get('name') or f'Page {i + 1}'),
             'nodes': p.get('nodes') or [],
             'height': p.get('height') or 0,
             'width': p.get('width') or 0} for i, p in enumerate(pages)]


def action_summary(event, page_names, item_labels):
    """One readable line for an interaction, e.g. 'Click / tap -> Go to a page [Details]'."""
    event = proto.event_data({'event': event}) if event else {}
    if not event:
        return ''
    schema = proto.SCHEMA
    trigger = next((t['name'] for t in schema['triggers'] if t['id'] == event.get('trigger')), event.get('trigger', ''))
    action = next((a['name'] for a in schema['actions'] if a['id'] == event.get('targetType')), event.get('targetType', ''))
    target = ''
    kind = event.get('targetType')
    if kind in ('page', 'anchor'):
        target = page_names.get(event.get('targetPageId'), '')
        if kind == 'anchor':
            label = item_labels.get(event.get('targetId'), event.get('targetId', ''))
            target = f"{target + ' / ' if target else ''}{label}"
    elif kind in ('overlay-open', 'overlay-swap', 'change', 'state', 'toast'):
        target = item_labels.get(event.get('targetId'), event.get('targetId', ''))
    elif kind == 'link':
        target = event.get('url', '')
    elif kind == 'variable':
        target = f"{event.get('variable', '')}={event.get('value', '')}"
    parts = [f'{trigger} -> {action}']
    if target:
        parts.append(f'[{target}]')
    if event.get('conditionKey'):
        parts.append(f"only if {event['conditionKey']} == {event.get('conditionValue', '')}")
    if event.get('transition') and event['transition'] != 'instant':
        parts.append(f"transition: {event['transition']}")
    if kind == 'state' and event.get('nextState'):
        parts.append(f"state: {event['nextState']}")
    return ' '.join(parts)


def build_ir(title, design, plan=None):
    """Build the normalized IR for a design payload."""
    pages = normalize_pages(design)
    mobile = bool(design.get('mobile'))
    ref_width = 390 if mobile else 1440
    default_height = design.get('height') or (844 if mobile else 810)
    if plan is None:
        plan = stack_registry.resolve_stack(
            design.get('stack'), 'Mobile app' if mobile else 'Web app',
            bool(design.get('static_no_js')))['plan']
    params = grid_params(ref_width)

    page_names = {p['id']: p['name'] for p in pages}
    labels, colors, fonts = {}, {}, {}
    for page in pages:
        for node in page['nodes']:
            uid = node.get('uid')
            if uid:
                labels[uid] = node.get('label') or node.get('caption') or uid
            for key in ('tint', 'secondary', 'outline', 'uiFill'):
                value = node.get(key)
                if isinstance(value, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', value):
                    colors[value] = colors.get(value, 0) + 1
            if node.get('kind') == 'Text' and node.get('family'):
                fonts[node['family']] = fonts.get(node['family'], 0) + 1

    items_out, interactions, pages_out = [], [], []
    for page in pages:
        page_w = float(page.get('width') or ref_width)
        page_h = float(page.get('height') or default_height)
        page_items = []
        for node in page['nodes']:
            if not isinstance(node, dict):
                continue
            node = node_defaults.with_defaults(node)
            uid = node.get('uid')
            if not uid:
                continue
            entry = {
                'pageId': page['id'], 'uid': uid, 'kind': node.get('kind', ''),
                'label': node.get('label') or node.get('caption') or uid,
                'semantic': node.get('semantic') or 'Auto',
                'box': item_box(node, page_w, page_h, ref_width=ref_width, params=params),
                'geometry': item_geometry(node),
            }
            settings = behaviour.settings(node)
            if settings:
                entry['behaviour'] = settings
            handoff = wire.spec(node)
            if handoff:
                entry['handoff'] = handoff
            motion_record = motion(node)
            if motion_record:
                entry['motion'] = motion_record
            vis = visibility(node)
            if vis:
                entry['visibility'] = vis
            resp = responsive(node)
            if resp:
                entry['responsive'] = resp
            items_out.append(entry)
            page_items.append(entry)
            clean = proto.event_data(node)
            if clean:
                interactions.append({
                    'pageId': page['id'], 'uid': uid,
                    'label': node.get('label') or node.get('caption') or uid,
                    'trigger': clean.get('trigger'), 'action': clean.get('targetType'),
                    'targetPageId': clean.get('targetPageId') or '',
                    'targetId': clean.get('targetId') or '',
                    'summary': action_summary(clean, page_names, labels),
                })
        pages_out.append({'id': page['id'], 'name': page['name'],
                          'width': int(page_w), 'height': int(page_h),
                          'items': len(page['nodes']),
                          'itemRefs': [i['uid'] for i in page_items]})

    # Stable content-addressed ids/hashes, computed over the raw page nodes so
    # parent/child structure is available. Unrelated edits leave sibling
    # hashes untouched (see content_hash).
    from . import content_hash
    for page in pages:
        page_hashes = content_hash.hash_tree(page['nodes'])
        for entry in items_out:
            if entry['pageId'] != page['id']:
                continue
            record = page_hashes.get(entry['uid'])
            if record:
                entry['id'] = record['id']
                entry['contentHash'] = record['hash']

    return {
        'project': title,
        'platform': 'mobile' if mobile else 'web',
        'canvas': {
            'refWidth': ref_width,
            'columns': params['columns'],
            'gutter': params['gutter'],
            'padding': params['padding'],
            'columnWidth': params['columnWidth'],
            'height': int(default_height),
        },
        'stack': {
            'selected': (plan or {}).get('selected') or [],
            'plan': plan or {},
        },
        'tokens': {
            'colors': [c for c, _ in sorted(colors.items(), key=lambda kv: (-kv[1], kv[0]))],
            'fonts': [f for f, _ in sorted(fonts.items(), key=lambda kv: (-kv[1], kv[0]))],
        },
        'pages': pages_out,
        'items': items_out,
        'interactions': interactions,
    }


def manifest_from_ir(ir, family, stack_tokens):
    """The documented ``design-manifest.json`` view of the IR.

    ``box`` keeps exactly the pixel ``x/y/w/h``; normalized ratios, grid
    tracks, aspect ratio and permanent path geometry are separate keys so the
    manifest stays readable for both humans and agents.
    """
    items = []
    for entry in ir['items']:
        box = entry['box']
        item = {
            'pageId': entry['pageId'], 'uid': entry['uid'], 'kind': entry['kind'],
            'label': entry['label'], 'semantic': entry['semantic'],
            'id': entry.get('id', ''),
            'contentHash': entry.get('contentHash', ''),
            'box': {'x': box['x'], 'y': box['y'], 'w': box['w'], 'h': box['h']},
            'boxNormalized': box['normalized'],
            'column': box['column'],
            'aspect': box['aspect'],
            'geometry': entry['geometry'],
        }
        if entry.get('behaviour'):
            item['behaviour'] = entry['behaviour']
        if entry.get('handoff'):
            item['handoff'] = entry['handoff']
        if entry.get('motion'):
            item['motion'] = entry['motion']
        if entry.get('visibility'):
            item['visibility'] = entry['visibility']
        if entry.get('responsive'):
            item['responsive'] = entry['responsive']
        items.append(item)
    plan = ir['stack']['plan']
    return {
        'project': ir['project'],
        'stack': stack_tokens,
        'exportFamily': family,
        'platform': ir['platform'],
        'canvas': ir['canvas'],
        'stackPlan': plan,
        # Audited capability mode, so a manifest reader can tell a static/no-JS
        # baseline export from a full interactive one.
        'exportMode': plan.get('mode', 'standard'),
        'staticNoJs': bool(plan.get('static_no_js')),
        'approved': bool(plan.get('approved')),
        'tier': plan.get('tier', 'handoff_only'),
        'tokens': ir['tokens'],
        'pages': [{'id': p['id'], 'name': p['name'], 'width': p['width'],
                   'height': p['height'], 'items': p['items']} for p in ir['pages']],
        'items': items,
        'interactions': ir['interactions'],
    }
