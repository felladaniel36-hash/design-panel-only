"""Hand-authored coverage pages for the golden export tests.

The template fixture (scripts/gen_template_fixture.js) covers Text, Frame and
Rectangle nodes. This builds the remaining renderer branches: icons (legacy and
Material), ellipse sectors, polygons, vector paths, curved text,
design sections, groups, sticky behaviour, page/toast events, motion, hidden and
mobile-hidden nodes. Output: tests/fixtures/coverage_fixture.json.

usage: python3 scripts/gen_coverage_fixture.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
W_DESK, W_PHONE = 1440, 390
PATH_D = 'M12 2 L22 22 L2 22 Z'


def node(uid, kind, box, **fields):
    sx, sy, sw, sh = box
    base = dict(uid=uid, kind=kind, label=uid, caption='', sx=sx, sy=sy, sw=sw, sh=sh,
                parentUid='', groupUid='', semantic='Auto', tint='#111111', fill='None',
                outline='#000000', stroke=1, padding=8, fontSize=16, weight=400,
                leading=120, alignment='Left', family='sans-serif')
    base.update(fields)
    return base


def page(pid, name, width, height):
    nodes = [
        node('sec', 'Design Section', (0, 0, 1, 0.5), label='Hero section', semantic='section'),
        node('frm', 'Frame', (0.05, 0.05, 0.9, 0.4), semantic='article', parentUid='sec',
             fill='Solid', tint='#f8fafc', motionPreset='fade', uiLabel='Article card'),
        node('h2', 'Text', (0.1, 0.1, 0.5, 0.08), caption='Coverage heading', semantic='h2',
             parentUid='frm', fontSize=32, weight=700),
        node('p1', 'Text', (0.1, 0.2, 0.6, 0.1), caption='A paragraph of body text.',
             semantic='p', parentUid='frm', paragraphText=True, autoText=False),
        node('btn', 'Text', (0.1, 0.33, 0.2, 0.05), caption='Go to page two', semantic='button',
             parentUid='frm', event={'trigger': 'click', 'targetType': 'page',
                                     'targetPageId': 'p2'}, uiType='kit-filled', uiFill='#1d4ed8'),
        node('toast', 'Text', (0.35, 0.33, 0.2, 0.05), caption='Show toast', semantic='button',
             parentUid='frm', event={'trigger': 'click', 'targetType': 'toast',
                                     'targetId': 'h2'}),
        node('ic1', 'Icon', (0.05, 0.5, 0.03, 0.03), caption='', assetName='arrow-right',
             assetProvider='', mobileHidden=True, parentUid='sec'),
        node('ic2', 'Icon', (0.1, 0.5, 0.03, 0.03), caption='', assetName='search',
             assetProvider='google-material', assetSvg=f'<svg viewBox="0 0 24 24"><path d="{PATH_D}"/></svg>',
             parentUid='sec'),
        node('ell', 'Ellipse', (0.2, 0.5, 0.1, 0.1), ellipseMode='Sector', arcStart=0,
             arcSweep=120, fill='Solid', tint='#20b7a0', parentUid='sec'),
        node('poly', 'Polygon', (0.35, 0.5, 0.1, 0.1), sides=6, fill='Solid', tint='#f59e0b',
             parentUid='sec'),
        # Step 16 purge: mirrors remap-on-load — Star→Polygon keeps the same
        # box + sides; Curve→Path keeps its points (kinds no longer exist).
        node('star', 'Polygon', (0.5, 0.5, 0.1, 0.1), sides=5, curve=50, fill='Solid',
             tint='#a855f7', parentUid='sec'),
        node('path', 'Path', (0.65, 0.5, 0.1, 0.1), vector=json.dumps({
            'nodes': [{'x': 0, 'y': 0, 'type': 'corner'}, {'x': 1, 'y': 0, 'type': 'corner'},
                      {'x': 0.5, 'y': 1, 'type': 'corner'}], 'closed': True}),
            closed=True, fill='Solid', tint='#0ea5e9', parentUid='sec'),
        node('curve', 'Path', (0.8, 0.5, 0.15, 0.1), points=json.dumps(
            [[0, 0.5, 0.1, 0], [1, 0.5, -0.1, 0]]), closed=False, parentUid='sec'),
        node('arc', 'Text', (0.1, 0.65, 0.4, 0.06), caption='Curved headline', textCurve=40,
             semantic='span', parentUid='sec'),
        node('grp', 'Group', (0.1, 0.75, 0.8, 0.12), label='Group of two', parentUid=''),
        node('g1', 'Rectangle', (0.12, 0.77, 0.2, 0.08), fill='Solid', tint='#e2e8f0', parentUid='grp'),
        node('g2', 'Rectangle', (0.4, 0.77, 0.2, 0.08), fill='Solid', tint='#cbd5e1', parentUid='grp'),
        node('hdr', 'Frame', (0, 0.92, 1, 0.08), semantic='header', uiLabel='Sticky footer',
             behaviour={'position': 'sticky', 'inset': 8, 'edge': 'bottom', 'feedback': True},
             parentUid='sec'),
        node('hid', 'Rectangle', (0.5, 0.6, 0.1, 0.1), hidden=True, parentUid='sec'),
        node('fnt', 'Text', (0.1, 0.86, 0.5, 0.05), caption='Google font run', semantic='p',
             fontSource='google', family='Inter', weight=600, parentUid='sec'),
    ]
    return {'id': pid, 'name': name, 'width': width, 'height': height, 'nodes': nodes}


pages = [page('p1', 'Coverage desktop', W_DESK, 810), page('p2', 'Coverage phone', W_PHONE, 844)]
out = ROOT / 'tests' / 'fixtures' / 'coverage_fixture.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(pages, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
print('wrote', len(pages), 'pages,', sum(len(p['nodes']) for p in pages), 'nodes')
