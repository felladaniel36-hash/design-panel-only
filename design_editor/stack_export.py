"""Export a design as separate source files in the project's chosen tech stack.

This is the project's export path (build stage 6): the normalized IR from
``design_ir`` is compiled into ordinary, separated source files following the
capability plan resolved by ``stack_registry``:

- the mandatory HTML baseline (semantic structure, unique target ids) is
  emitted for every page;
- the chosen CSS layer decides the style emission rule (external classes, CSS
  custom properties with fluid clamp math, or utility classes);
- the chosen JS/TS/template layer decides rendering (JSX/TSX components, Vue /
  Svelte single-file components, or EJS/Pug/Jinja/Blade templates), events and
  navigation (real page files, a hash router, or server routes).

A machine-readable ``design-manifest.json`` carries the IR — pages, items with
pixel and normalized boxes, grid tracks, permanent vector path geometry,
interactions, behaviour settings and design tokens — so an AI agent (or a
developer) can read the design and restructure it into production code.

Only the standard library is used. Output is deterministic so exports can be
diffed.
"""
import json
import re
from pathlib import Path

from .stack_markup import (
    slugify,
    component_name,
    unique_list,
    to_jsx,
    brace_safe,
    utilities_pass,
    token_block,
    shared_token_motion_css,
    page_scoped_css,
    fluid_css,
    fluid_body,
    scope_css,
    split_document,
)

from .stack_templates import (
    react_page,
    vue_page,
    svelte_page,
    html_page,
    index_page,
    APP_REACT,
    APP_VUE,
    APP_SVELTE,
    _entry_file,
    _main_js,
    _app_index_html,
    component_runtime,
    ejs_head,
    ejs_page,
    pug_layout,
    pug_page,
    jinja_layout,
    jinja_page,
    blade_layout,
    blade_page,
    express_app,
    express_package_json,
    flask_app,
    laravel_routes,
)


from .export_design import page_document
from .asset_bundle import merge_assets, resolve_asset_file, svg_document, unique_asset_path
from .twins import canonical_node_twins
from . import design_ir
from . import node_defaults
from . import panel_validation
from . import project_io
from . import stack_registry
from .design_ir import normalize_pages

def readme_text(title, design, plan, page_rows, assets=None):
    stack = design.get('stack') or 'not specified'
    page_list = '\n'.join(f'- `{row["path"]}` — {row["name"]}' for row in page_rows)
    notes = ''.join('- note: ' + str(n) + '\n' for n in plan['notes'])
    asset_note = ('- `assets/index.json` — asset bundle: %d entries (embedded SVGs and referenced files) under `assets/`.\n' % len(assets)) if assets else ''
    manifest_note = ''
    if plan['navigation'] == 'routes':
        if plan['server'] == 'express':
            manifest_note = '- `package.json` — npm dependencies and `npm start` script.\n'
        elif plan['server'] == 'flask':
            manifest_note = '- `requirements.txt` — Python dependencies for `app.py`.\n'
    run_commands = {
        'express': "Run `npm install`, then `npm start`; open the routes listed in `app.js`.",
        'flask': "Run `pip install -r requirements.txt`, then `python app.py`; open the routes listed there.",
        'laravel': "Copy `resources/views/` and `routes/web.php` into a Laravel app and open its routes.",
    }
    layout_hint = {
        'files': "Open `index.html` or any file under `pages/` in a browser. Each page is a\n"
                 "standalone document: page-to-page actions navigate between the files, variables\n"
                 "travel through sessionStorage, anchors arrive through the URL hash, and the\n"
                 "browser Back button returns to the previous page.",
        'router': "`index.html` loads the entry module, which mounts `App`; the URL hash\n"
                  "(`#page-1`, …) selects a page component. Each component calls\n"
                  "`startInteractions()` on mount (and cleans up its listeners on unmount), and\n"
                  "imports its own stylesheet and runtime module.",
        'routes': "Each page is a server template rendered at its own route. Run the bundled\n"
                  "server file (or map the views into your own app) and open the routes listed\n"
                  "in it; page-to-page actions navigate between the routes, variables travel\n"
                  "through sessionStorage, and anchors arrive through the URL hash.",
    }[plan['navigation']]
    if plan['navigation'] == 'routes':
        layout_hint = run_commands.get(plan['server'], layout_hint)
    style_note = {
        'classes': 'External stylesheets with percentage/`--sx` layout math.',
        'scoped': 'Page styles scoped under a wrapper class per component.',
        'utilities': 'Item-level styling emitted as utility classes; component CSS stays in the stylesheet.',
        'variables': 'Design tokens as CSS custom properties; typography uses fluid `clamp()` formulas.',
    }[plan['style']]
    tier = plan.get('tier', 'full')
    mode = plan.get('mode', 'standard')
    tier_line = {
        'full': 'Full export — every selected role is generated.',
        'baseline': 'Baseline export — valid output with caveats (see warnings below).',
        'handoff_only': 'Handoff only — no code generator for this selection; '
                        'manifest and handoff report only.',
    }[tier]
    mode_line = ('Static / no-JS mode: semantic HTML only, no interactions or '
                 'runtime.' if mode == 'static_no_js' else
                 'Standard mode: interactions and runtime are emitted.')
    warnings = ''.join('- warning: ' + str(w) + '\n' for w in plan.get('warnings') or [])
    missing = plan.get('missing_roles') or []
    missing_line = (''.join('- missing role: ' + r + '\n' for r in missing)
                    if missing else '')
    return f"""# {title} — exported source

Selected stack: {stack}
Export capability: **{tier}** — {tier_line}
Export mode: {mode_line}

Resolved through the stack capability matrix:

- structure (compulsory HTML baseline): **{plan['syntax']}** → `{plan['extension']}` files
- CSS layer: **{plan['cssLabel']}** — style rule `{plan['style']}`, layout math `{plan['layout']}`
- JS/TS/template layer: **{', '.join(plan['jsStack']) or 'plain JavaScript'}** — events `{plan['events']}`, navigation `{plan['navigation']}`
{notes}{warnings}{missing_line}
## Files

- `design-manifest.json` — machine-readable IR: pages, items with pixel and
  normalized boxes, grid column spans, aspect ratios, permanent vector path
  geometry, design tokens, interactions, behaviour and handoff settings.
- `design.json` — the exact project data saved by the editor.
{manifest_note}{asset_note}- `README.md` — this file.

Per page:
{page_list}

## Running the output

{layout_hint}

## What this markup is (and what it is not)

The components/templates reproduce the artboard faithfully: absolute positions,
sizes, colors, fonts, text and SVG come from the same IR, so layout matches the
canvas ({style_note}). They are an *interaction prototype*, not yet production
code:

- replace absolute positioning with your preferred layout system; the manifest
  keeps both the pixel boxes and the normalized ratios / column spans to make
  that translation mechanical;
- the `interactions` array in `design-manifest.json` lists every trigger,
  action, target and condition — wire those to your router, state and API;
- reuse `tokens.colors` and `tokens.fonts` from the manifest for your theme;
- per-item `behaviour` and `handoff` settings are recorded in the manifest and
  implemented by the runtime where they affect the prototype.

## Tracing elements back to the design

Every exported element carries `data-layer="<node uid>"` and every interaction
is declared in `design-manifest.json` with its page, node uid, trigger and
action, so an automated agent or developer can trace each element back to the
editor's document. Vector shapes keep their permanent path points under
`items[].geometry` (`d`, `viewBox`) so a manipulated shape never resets to an
unedited box.
"""


# --------------------------------------------------------------------------
# Folder writer
# --------------------------------------------------------------------------

def _export_node(n):
    """Defaults fill for export; ``cropMode`` rides only when "Out" (T8c) —
    absent means "In", matching save_project's disk form, so design.json
    stays byte-stable for In and round-trips Out on re-import."""
    if not isinstance(n, dict):
        return n
    n = canonical_node_twins(node_defaults.with_defaults(n))
    if n.get('cropMode') in (None, '', 'In'):
        n.pop('cropMode', None)
    return n


def write_folder(folder, title, design, project_dir=None):
    """Write the design as separate source files under ``folder/<project-slug>/``.

    ``project_dir`` is the project file's directory for relative asset paths.
    Returns the number of files written. Raises ValueError/OSError on bad input.
    """
    if not isinstance(design, dict):
        raise ValueError('Design data must be an object')
    # Resolve through the approval contract so the manifest and README carry
    # the audited tier, warnings and static/no-JS mode.
    approval = stack_registry.resolve_stack(
        design.get('stack'), 'Mobile app' if design.get('mobile') else 'Web app',
        bool(design.get('static_no_js')))
    plan = approval['plan']
    pages = normalize_pages(design)
    pages = [dict(page, nodes=[_export_node(n) for n in page['nodes']])
             for page in pages]
    try:
        panel_validation.validate_scene(pages)
    except project_io.ProjectIOError as exc:
        raise ValueError(str(exc)) from exc
    project_dir = project_dir or design.get('projectDirectory') or design.get('project_dir')
    merged_assets = merge_assets(design.get('assets'), pages)
    ir = design_ir.build_ir(title, dict(design, pages=pages), plan)
    root = Path(folder) / slugify(title, 'project')
    root.mkdir(parents=True, exist_ok=True)
    canvas_design = dict(design, placement='canvas', pages=pages)

    slugs = unique_list([slugify(p['name'], p['id']) for p in pages])
    components = unique_list([component_name(p['name']) for p in pages], separator='')
    written = []

    def put(relative, text):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        # newline='\n' keeps exported files byte-identical across platforms;
        # without it Windows text mode writes CRLF and the export goldens differ.
        target.write_text(text, encoding='utf-8', newline='\n')
        written.append(relative)

    def put_bytes(relative, data):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        written.append(relative)

    runtime_mode = 'router' if plan['navigation'] == 'router' else 'files'
    urls = {}
    if plan['navigation'] == 'routes':
        urls = {p['id']: f"/{slugs[i]}" for i, p in enumerate(pages)}
    elif plan['navigation'] == 'files':
        urls = {p['id']: f"{slugs[i]}.html" for i, p in enumerate(pages)}

    docs = {}
    for page in pages:
        docs[page['id']] = split_document(page_document(
            title, canvas_design, page,
            navigation=runtime_mode, page_urls=urls or None))

    # The rendered page currently generates only trusted Google Fonts link tags.
    # Preserve each page's links and union them for shared entry/layout files.
    font_links = {page['id']: re.findall(r'<link\b[^>]*>', docs[page['id']]['head'])
                  for page in pages}
    shared_font_links = '\n'.join(dict.fromkeys(link for links in font_links.values() for link in links))

    def styled(body, css):
        if plan['style'] == 'utilities':
            body = utilities_pass(body)
        if plan['layout'] == 'fluid':
            body = fluid_body(body)
            css = token_block(ir) + fluid_css(css)
        return body, css

    put('design-manifest.json', json.dumps(
        design_ir.manifest_from_ir(ir, plan['family'], stack_registry.tokens_of(design.get('stack'))),
        indent=2) + '\n')
    # design.json records the exported design: the flat items list is rebuilt
    # from every saved page so multi-page exports never ship a stale active-page
    # snapshot (the editor's flat `items` payload only covers the open page).
    record = dict(design)
    record.pop('projectDirectory', None)
    record.pop('project_dir', None)
    if design.get('pages'):
        record['pages'] = pages
    record['items'] = [n for p in pages for n in p['nodes']]
    if merged_assets or 'assets' in design:
        record['assets'] = [entry for entry, _node in merged_assets]
    put('design.json', json.dumps(record, indent=1) + '\n')

    # ---- Asset bundle: merge top-level metadata with scene icons, then materialize.
    asset_rows, used_paths = [], {'assets/index.json'}
    for entry, node in merged_assets:
        aid = entry['id']
        row = {key: value for key, value in entry.items() if key not in ('svg', 'file', 'source')}
        row.setdefault('name', aid)
        row.setdefault('provider', '')
        row['source'] = 'embedded' if node is not None or entry.get('svg') else 'file'
        source = entry.get('file')
        if source:
            resolved = resolve_asset_file(source, project_dir)
            if resolved.is_file():
                row['file'] = unique_asset_path(resolved.name, used_paths)
                put_bytes(row['file'], resolved.read_bytes())
                row['source'] = 'file'
            else:
                row['file'] = None
                row['missing'] = str(resolved)
                if str(source) != str(resolved):
                    row['requested'] = str(source)
                row['source'] = 'file'
        else:
            svg = svg_document(entry.get('svg'), node)
            if svg:
                row['file'] = unique_asset_path(f"{slugify(aid, 'asset')}.svg", used_paths)
                put(row['file'], svg if svg.endswith('\n') else svg + '\n')
        asset_rows.append(row)
    if asset_rows:
        put('assets/index.json', json.dumps({'assets': asset_rows}, indent=2) + '\n')
        for row in asset_rows:
            if row.get('file') and not (root / row['file']).is_file():
                raise ValueError(f"Asset file missing after export: {row['file']}")

    page_rows = []
    # Contract: a browser never loads TypeScript. ``plan['scriptExtension']``
    # already enforces this for the registry, but the emitter re-checks so a
    # hand-edited plan or a future branch cannot reintroduce a ``.ts`` href.
    browser_delivered = bool(plan.get('browserDelivered')) or plan['family'] == 'html' \
        or plan['structure'] in ('ejs', 'pug', 'jinja', 'blade')
    script_ext = '.js' if browser_delivered else plan['scriptExtension']
    if script_ext == '.ts':
        # Component stack with a real build step; a browser still never loads
        # the source directly, so the emitted <script> href stays .js and the
        # TS source is compiled by the stack's own toolchain.
        script_ext = '.js'
    plan = dict(plan, scriptExtension=script_ext)
    # HTML pages load their script as an ES module; template/component stacks
    # wire theirs through the server entry or the router.
    module_script = script_ext == '.js' and plan['family'] == 'html'

    if plan['structure'] in ('ejs', 'pug', 'jinja', 'blade'):
        # ---- Template layer: views + public assets + a small server entry.
        for i, page in enumerate(pages):
            slug, component = slugs[i], components[i]
            body, css = styled(docs[page['id']]['body'], docs[page['id']]['css'])
            script_href = f'/scripts/{slug}{script_ext}'
            css_href = f'/styles/{slug}.css'
            title_tag = f"{title} — {page['name']}"
            put(f'public/styles/{slug}.css', css + '\n')
            put(f'public/scripts/{slug}{script_ext}', '\n\n'.join(docs[page['id']]['scripts']) + '\n')
            if plan['syntax'] == 'ejs':
                put(f'views/pages/{slug}.ejs', ejs_page(title_tag, body, css_href, script_href))
            elif plan['syntax'] == 'pug':
                put(f'views/pages/{slug}.pug', pug_page(body))
            elif plan['syntax'] == 'jinja':
                put(f'templates/pages/{slug}.jinja2', jinja_page(title_tag, body, f'styles/{slug}.css', f'scripts/{slug}{script_ext}'))
            else:
                put(f'resources/views/pages/{slug}.blade.php', blade_page(title_tag, body, f'styles/{slug}.css', f'scripts/{slug}{script_ext}'))
            page_rows.append({'id': page['id'], 'name': page['name'], 'slug': slug,
                              'path': f'{plan["syntax"]}-view:{slug}', 'file': f'{slug}{plan["extension"]}'})
        if plan['syntax'] == 'ejs':
            put('views/partials/head.ejs', ejs_head().replace('</head>', shared_font_links + '\n</head>'))
            put('views/partials/foot.ejs', "<script src=\"<%= script %>\"></script>\n</body>\n</html>\n")
            put('app.js', express_app(title, page_rows, script_ext))
            put('package.json', express_package_json(slugify(title, 'project'), 'ejs'))
        elif plan['syntax'] == 'pug':
            put('views/layout.pug', pug_layout().replace('  body\n', ''.join('    | ' + link + '\n' for link in dict.fromkeys(link for links in font_links.values() for link in links)) + '  body\n'))
            put('app.js', express_app(title, page_rows, script_ext, engine='pug'))
            put('package.json', express_package_json(slugify(title, 'project'), 'pug'))
        elif plan['syntax'] == 'jinja':
            put('templates/base.jinja2', jinja_layout().replace('</head>', shared_font_links + '\n</head>'))
            put('app.py', flask_app(title, page_rows, script_ext))
            put('requirements.txt', 'flask>=3.0,<4\n')
        else:
            put('resources/views/layouts/base.blade.php', blade_layout().replace('</head>', shared_font_links + '\n</head>'))
            put('routes/web.php', laravel_routes(page_rows))
    elif plan['family'] == 'html':
        # ---- HTML family: one folder per page under pages/<slug>/, plus a
        # shared token/motion stylesheet every page links.
        rendered = []
        for i, page in enumerate(pages):
            slug = slugs[i]
            body, css = styled(docs[page['id']]['body'], docs[page['id']]['css'])
            rendered.append((page, slug, body, css))
        put('styles/tokens.css', shared_token_motion_css(ir, [r[3] for r in rendered]))
        for page, slug, body, css in rendered:
            scoped = page_scoped_css(css, ir)
            put(f'pages/{slug}/styles.css', scoped + '\n')
            put(f'pages/{slug}/scripts{script_ext}',
                '\n\n'.join(docs[page['id']]['scripts']) + '\n')
            head_links = ('<link rel="stylesheet" href="../../styles/tokens.css">\n'
                          '<link rel="stylesheet" href="./styles.css">\n')
            document = html_page(f"{title} — {page['name']}", './styles.css', body,
                                 f'./scripts{script_ext}',
                                 module_script=module_script)
            # html_page emits one stylesheet link; add the shared tokens sheet
            # ahead of it and keep the per-page sheet.
            document = document.replace(
                '<link rel="stylesheet" href="./styles.css">',
                head_links.rstrip('\n'))
            document = document.replace('</head>',
                                        '\n'.join(font_links[page['id']]) + '\n</head>')
            put(f'pages/{slug}/index.html', document)
            page_rows.append({'id': page['id'], 'name': page['name'], 'slug': slug,
                              'path': f'pages/{slug}/', 'file': f'{slug}/index.html'})
        put('index.html', index_page(title, page_rows))
    else:
        # ---- Component families: per-page components + a small hash router.
        extension = plan['extension']
        imports, mapping = [], []
        for i, page in enumerate(pages):
            slug, component = slugs[i], components[i]
            scope = f'page-scope-{slug}'
            body, css = styled(docs[page['id']]['body'], docs[page['id']]['css'])
            if 'class="canvas-page"' not in body:
                raise ValueError('Exported page has an unexpected root element')
            body = f'<div class="{scope}">' + body + '</div>'
            css = scope_css(css, scope)
            css_href, runtime_href = f'../styles/{slug}.css', f'../runtime/{slug}.js'
            put(f'src/styles/{slug}.css', css + '\n')
            put(f'src/runtime/{slug}.js', component_runtime(docs[page['id']]['scripts']))
            if plan['family'] == 'react':
                source = react_page(component, css_href, runtime_href, to_jsx(body),
                                    typed=(plan['language'] == 'ts'))
                imports.append(f"import {component} from './pages/{component}{extension}';")
            elif plan['family'] == 'vue':
                source = vue_page(css_href, runtime_href, brace_safe(body))
                imports.append(f"import {component} from './pages/{component}.vue';")
            else:
                source = svelte_page(css_href, runtime_href, brace_safe(body, attrs=True))
                imports.append(f"import {component} from './pages/{component}.svelte';")
            put(f'src/pages/{component}{extension}', source)
            mapping.append(f"'{page['id']}': {component}")
            page_rows.append({'id': page['id'], 'name': page['name'],
                              'path': f'src/pages/{component}{extension}',
                              'file': f'{component}{extension}'})
        first_id = pages[0]['id']
        app_template = {'react': APP_REACT, 'vue': APP_VUE, 'svelte': APP_SVELTE}[plan['family']]
        app_ext = extension
        entry = _entry_file(plan['family'], app_ext)
        put(f'src/App{app_ext}',
            app_template.replace('{PAGE_IMPORTS}', '\n'.join(imports))
                        .replace('{PAGE_MAP}', '{' + ', '.join(mapping) + '}')
                        .replace('{FIRST_ID}', first_id))
        put(entry, _main_js(plan['family'], app_ext))
        put('index.html', _app_index_html(title, entry).replace('</head>', shared_font_links + '\n</head>'))

    put('README.md', readme_text(title, design, plan, page_rows, asset_rows))
    return len(written)
