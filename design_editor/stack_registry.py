"""Stack capability and math registry — the compulsory HTML + stack matrix.

Every project starts from the mandatory HTML baseline (semantic structure with
unique target ids). Each selected stack item declares, in this central table:

- ``extension`` / ``syntax``   — output file extension and syntax flavour
- ``layout``                   — layout math mode: ``proportional`` (percentage
  / grid tracks), ``fluid`` (clamp/scale formulas) or ``tokens`` (utility /
  breakpoint tokens)
- ``style``                    — style emission rule: external ``classes``,
  CSS custom-properties/``variables``, ``utilities`` classes, or ``scoped``
  module styles
- ``events``                   — event emission rule: vanilla DOM
  ``listeners``, component ``props`` lifecycle, or template ``helpers``
- ``navigation``               — navigation emission rule: real page ``files``,
  a hash ``router`` for components, or server route ``routes``

Multi-stack production resolves conflicts by priority order: the HTML layer
provides structure, the chosen CSS layer provides styling/layout math, and the
chosen JS/TS/template layer provides state, events and rendering. The result
is a :func:`resolve` plan that the exporters follow.

``resolve`` is the pure capability plan; :func:`resolve_stack` wraps it in the
approval contract (triad roles, :class:`ExportTier`, explicit warnings) that the
setup dialog, exporters and manifest consume. Unrecognized tokens are surfaced
as warnings and a downgraded tier — never silently exported as plain HTML while
the README still names the selected stack.

Only the standard library is used.
"""

import re

# --------------------------------------------------------------------------
# Capability rows. Keys are lower-case catalog names (catalog.js).
# --------------------------------------------------------------------------

def _row(**kw):
    row = dict(extension='.html', syntax='html', layout='proportional',
               style='classes', events='listeners', navigation='files',
               family='html', server='', label='')
    row.update(kw)
    return row


# Structure syntaxes (the HTML baseline is always emitted; these pick the file
# syntax and extension the baseline is written as).
STRUCTURE = {
    'html':  _row(label='HTML pages'),
    'jsx':   _row(extension='.jsx', syntax='jsx', family='react', events='props',
                  navigation='router', label='JSX components'),
    'tsx':   _row(extension='.tsx', syntax='tsx', family='react', events='props',
                  navigation='router', label='TSX components'),
    'ejs':   _row(extension='.ejs', syntax='ejs', events='helpers',
                  navigation='routes', server='express', label='EJS templates'),
    'pug':   _row(extension='.pug', syntax='pug', events='helpers',
                  navigation='routes', server='express', label='Pug templates'),
    'jinja': _row(extension='.jinja2', syntax='jinja', events='helpers',
                  navigation='routes', server='flask', label='Jinja templates'),
    'blade': _row(extension='.blade.php', syntax='blade', events='helpers',
                  navigation='routes', server='laravel', label='Blade templates'),
}

# CSS layers: styling emission rule + layout math mode.
CSS = {
    'css':         _row(style='classes', layout='proportional', label='External CSS'),
    'bootstrap':   _row(style='classes', layout='proportional', label='CSS + framework classes'),
    'bulma':       _row(style='classes', layout='proportional', label='CSS + framework classes'),
    'foundation':  _row(style='classes', layout='proportional', label='CSS + framework classes'),
    'materialize': _row(style='classes', layout='proportional', label='CSS + framework classes'),
    'sass (scss)': _row(style='variables', layout='fluid', label='CSS variables + fluid clamp math'),
    'less':        _row(style='variables', layout='fluid', label='CSS variables + fluid clamp math'),
    'stylus':      _row(style='variables', layout='fluid', label='CSS variables + fluid clamp math'),
    'postcss':     _row(style='variables', layout='fluid', label='CSS variables + fluid clamp math'),
    'tailwind css': _row(style='utilities', layout='tokens', label='Utility classes'),
    'unocss':      _row(style='utilities', layout='tokens', label='Utility classes'),
    'windi css':   _row(style='utilities', layout='tokens', label='Utility classes'),
    'tachyons':    _row(style='utilities', layout='tokens', label='Utility classes'),
    'daisyui':     _row(style='utilities', layout='tokens', label='Utility classes'),
    'shadcn ui':   _row(style='utilities', layout='tokens', label='Utility classes'),
    'flowbite':    _row(style='utilities', layout='tokens', label='Utility classes'),
}

# Component frameworks (the rendering layer).
FRAMEWORKS = {
    'react': 'react', 'next.js': 'react', 'nextjs': 'react', 'preact': 'react', 'solid': 'react', 'solidjs': 'react',
    'remix': 'react', 'gatsby': 'react',
    'vue': 'vue', 'nuxt': 'vue', 'vuetify': 'vue', 'quasar': 'vue',
    'svelte': 'svelte', 'sveltekit': 'svelte',
}

# Server runtimes that can host the template layers.
SERVERS = {'express', 'fastify', 'nestjs', 'hono', 'koa', 'elysia', 'flask', 'laravel'}

# Language layer: picks the script file extension for the emitted scripts.
LANGUAGES = {'javascript', 'typescript'}

# Priority order for multi-stack conflict resolution (first match wins).
STRUCTURE_PRIORITY = ('tsx', 'jsx', 'blade', 'jinja', 'ejs', 'pug', 'html')
CSS_PRIORITY = ('tailwind css', 'unocss', 'windi css', 'tachyons', 'daisyui',
                'shadcn ui', 'flowbite', 'sass (scss)', 'less', 'stylus',
                'postcss', 'css', 'bootstrap', 'bulma', 'foundation', 'materialize')
RENDER_PRIORITY = ('react', 'vue', 'svelte', 'tsx', 'jsx', 'blade', 'jinja',
                   'ejs', 'pug', 'html')

# --------------------------------------------------------------------------
# Catalog name normalization
# --------------------------------------------------------------------------
# ``catalog.js`` carries display metadata only (name, initials, colour,
# category, platform, description). The registry owns export capability and
# speaks internal tokens. This table maps each catalog display name to the
# registry token it resolves to, so a selection saved from the dialog
# ("HTML + CSS + JavaScript") always reaches the generator. A catalog name
# absent here is *not* silently HTML — it is reported as unmapped by
# :func:`resolve_stack` (the silent-fallback ban).
CATALOG_ALIASES = {
    'html': 'html', 'jsx': 'jsx', 'tsx': 'tsx', 'ejs': 'ejs', 'pug': 'pug',
    'jinja': 'jinja', 'blade': 'blade',
    'css': 'css', 'tailwind css': 'tailwind css', 'unocss': 'unocss',
    'windi css': 'windi css', 'tachyons': 'tachyons', 'bootstrap': 'bootstrap',
    'bulma': 'bulma', 'foundation': 'foundation', 'materialize': 'materialize',
    'sass (scss)': 'sass (scss)', 'sass': 'sass (scss)', 'scss': 'sass (scss)',
    'less': 'less', 'stylus': 'stylus',
    'postcss': 'postcss', 'daisyui': 'daisyui', 'shadcn ui': 'shadcn ui',
    'flowbite': 'flowbite',
    'javascript': 'javascript', 'typescript': 'typescript',
    'react': 'react', 'preact': 'preact', 'vue': 'vue', 'svelte': 'svelte',
    'solid': 'solid', 'next.js': 'next.js', 'nuxt': 'nuxt',
    'sveltekit': 'sveltekit', 'remix': 'remix',
    'express': 'express', 'fastify': 'fastify', 'nestjs': 'nestjs',
    'hono': 'hono', 'koa': 'koa', 'elysia': 'elysia',
    'flask': 'flask', 'laravel': 'laravel',
}


# Alias keys that are not catalog display names but accepted shorthand.
CONVENIENCE_ALIASES = frozenset({'sass', 'scss'})


def catalog_token(name):
    """Registry token for a catalog display name, or ``None`` when unmapped."""
    key = str(name or '').strip().lower()
    return CATALOG_ALIASES.get(key)


# --------------------------------------------------------------------------
# Export capability contract
# --------------------------------------------------------------------------
# ``resolve`` below is the pure capability plan. ``resolve_stack`` wraps it in
# the approval contract the setup dialog and exporters consume: a triad of
# structure/style/runtime roles, a capability tier, and explicit warnings.
# The silent-fallback ban is enforced here — a selection that cannot produce
# first-class code is downgraded and warned about, never quietly exported as
# plain HTML while the README still names the selected stack.

from enum import Enum


class ExportTier(str, Enum):
    """How much code a resolved stack can produce."""
    FULL = 'full'            # first-class multi-file generator
    BASELINE = 'baseline'    # valid output with explicit caveats (static, adapter, partial)
    HANDOFF_ONLY = 'handoff_only'  # manifest + handoff report, no code generator


# Catalog tokens that describe native/mobile SDKs. In Mobile layout mode these
# cannot be exported natively yet, so the selection is handoff/spec only.
NATIVE_MOBILE = frozenset({
    'flutter', 'dart', 'react native', 'expo', 'nativewind', 'nativescript',
    'ionic', 'capacitor', 'kotlin', 'jetpack compose', 'android views / xml',
    'kotlin multiplatform (kmp)', 'android sdk', 'swift', 'swiftui', 'uikit',
    '.net maui', 'xamarin', 'codename one',
})

# Every token the registry can act on. A catalog entry outside this set has no
# export capability and must be warned about (never silently ignored).
CAPABILITY_TOKENS = frozenset(STRUCTURE) | frozenset(CSS) | frozenset(FRAMEWORKS) \
    | frozenset(SERVERS) | frozenset(LANGUAGES)

# Stacks whose output is delivered to a browser as-is (no build step).
BROWSER_DELIVERED = frozenset(('html', 'ejs', 'pug', 'jinja', 'blade'))

# Triad roles for the Web approval gate.
ROLE_STRUCTURE = 'structure'
ROLE_STYLE = 'style'
ROLE_RUNTIME = 'runtime'
ROLES = (ROLE_STRUCTURE, ROLE_STYLE, ROLE_RUNTIME)


def is_mapped(name):
    """True when the registry has a capability row for this catalog token."""
    return name in CAPABILITY_TOKENS


# Component stacks produce real structure files (.tsx/.jsx/.vue/.svelte), so
# their syntax token counts as the structure role even though the framework
# also owns rendering.
COMPONENT_STRUCTURE = frozenset(('tsx', 'jsx'))


def triad_roles(names):
    """Split resolved catalog tokens into the structure/style/runtime triad."""
    structure = [n for n in names if n in STRUCTURE or n in COMPONENT_STRUCTURE]
    style = [n for n in names if n in CSS]
    runtime = [n for n in names if n in FRAMEWORKS or n in LANGUAGES]
    return structure, style, runtime


def browser_script_extension(plan):
    """Extension for scripts a browser loads directly.

    Browser-delivered stacks have no build step, so their ``<script>`` tags must
    always reference ``.js``. ``.ts``/``.tsx`` is reserved for component stacks
    with a real build contract (React/Vue/Svelte).
    """
    return '.js'


def resolve_stack(selection, mode='Web app', static_no_js=False):
    """Resolve a stack selection into an approval contract.

    Returns ``{'approved', 'tier', 'missing_roles', 'warnings', 'plan'}``.
    ``plan`` is the capability plan from :func:`resolve` augmented with the
    tier, warnings, missing roles and the static/no-JS audit flag.
    """
    plan = dict(resolve(selection))
    names = list(plan.get('selected') or [])
    warnings = [str(n) for n in (plan.get('notes') or [])]

    # The triad is read from the *resolved* plan (the roles the exporter will
    # actually use), not from the raw selection — otherwise "React + TypeScript"
    # looks structure-less even though it emits .tsx.
    structure, style, runtime = triad_roles(
        [plan.get('structure')] + list(plan.get('cssStack') or [])
        + list(plan.get('jsStack') or []))
    missing = []
    if not structure:
        missing.append(ROLE_STRUCTURE)
    # A component framework supplies its own styling/runtime contract (scoped
    # styles, props lifecycle), so an explicit CSS/JS selection is only
    # required for the plain HTML baseline.
    component_stack = any(n in FRAMEWORKS for n in names)
    if not static_no_js and not style and not component_stack:
        missing.append(ROLE_STYLE)
    if not static_no_js and not runtime and not component_stack:
        missing.append(ROLE_RUNTIME)

    unmapped = [n for n in names if not is_mapped(n)]

    native = [n for n in names if n in NATIVE_MOBILE]
    mobile_native = mode == 'Mobile app' and bool(native) and plan.get('family') == 'html'
    if mobile_native:
        warnings.append(f"{', '.join(native)} is a native mobile stack; this build "
                        "exports responsive web at 390 px, so the selection is "
                        "handoff/spec only until a native exporter exists.")

    if not names:
        tier = ExportTier.HANDOFF_ONLY
    elif not structure:
        # No structure role means no code files at all.
        tier = ExportTier.HANDOFF_ONLY
    elif missing:
        # A required role is absent (e.g. HTML baseline with no CSS layer).
        tier = ExportTier.BASELINE
    elif static_no_js or unmapped or mobile_native:
        tier = ExportTier.BASELINE
    else:
        tier = ExportTier.FULL

    approved = not missing and tier in (ExportTier.FULL, ExportTier.BASELINE)
    plan.update({
        'tier': tier.value,
        'missing_roles': list(missing),
        'approved': approved,
        'warnings': warnings,
        'static_no_js': bool(static_no_js),
        'mode': 'static_no_js' if static_no_js else 'standard',
    })
    return {'approved': approved, 'tier': tier, 'missing_roles': list(missing),
            'warnings': warnings, 'plan': plan}


def tokens_of(stack):
    """Split the saved stack label ("React + Tailwind CSS") into lower-case names."""
    return [t.strip().lower() for t in re.split(r'[+,/|]', stack or '') if t.strip()]


def normalize_tokens(stack):
    """Map a saved stack label to registry tokens, keeping unmapped names.

    Returns ``(tokens, unmapped)``. Mapped catalog names become their registry
    token; anything the registry does not know is preserved verbatim so
    :func:`resolve_stack` can warn instead of silently dropping it.
    """
    tokens, unmapped = [], []
    for name in tokens_of(stack):
        token = catalog_token(name)
        if token is None:
            unmapped.append(name)
            tokens.append(name)
        else:
            tokens.append(token)
    return list(dict.fromkeys(tokens)), list(dict.fromkeys(unmapped))


def resolve(stack):
    """Resolve selected stack items into one export plan.

    Multi-stack production calculation: the HTML structure is compulsory and
    always emitted first; the chosen CSS layer decides styling and layout math;
    the chosen JS/TS/template layer decides rendering, events and navigation.
    Conflicts resolve by the priority tables above, so any combination of the
    catalog's options yields one deterministic plan.
    """
    names, unmapped = normalize_tokens(stack)
    chosen = set(names)
    notes = []
    for name in unmapped:
        notes.append(f"'{name}' has no export capability in this build; it is recorded "
                     "in the manifest and handoff report only.")

    # --- Render layer: one of the component frameworks or template syntaxes.
    render_candidates = chosen | {FRAMEWORKS[name] for name in chosen if name in FRAMEWORKS}
    render = next((r for r in RENDER_PRIORITY if r in render_candidates), 'html')
    family = FRAMEWORKS.get(render, STRUCTURE.get(render, STRUCTURE['html'])['family'])
    aliases = [name for name in names if name in FRAMEWORKS and name != FRAMEWORKS[name]
               and FRAMEWORKS[name] == family]
    if aliases:
        notes.append(f"{', '.join(aliases)} uses the generic {family} component scaffold; "
                     "framework-specific routing, configuration and dependencies are not generated.")
    templates = [s for s in STRUCTURE_PRIORITY[:-1] if s in chosen and s not in ('jsx', 'tsx')]
    if family in ('react', 'vue', 'svelte') and templates:
        notes.append(f"{', '.join(templates)} template output is skipped: the "
                     f"{family} component layer takes priority in the stack matrix.")

    # --- Language layer.
    language = 'ts' if ('typescript' in chosen or 'tsx' in chosen) else 'js'

    # --- Structure syntax (extension the HTML baseline is written as).
    if family == 'react':
        structure = 'tsx' if (language == 'ts' or render == 'tsx') else 'jsx'
    elif family in ('vue', 'svelte'):
        structure = 'html'  # wrapped in .vue / .svelte single-file components
    else:
        structure = render if render in STRUCTURE else 'html'

    row = STRUCTURE.get(structure, STRUCTURE['html'])
    extension = {'react': '.tsx' if structure == 'tsx' else '.jsx',
                 'vue': '.vue', 'svelte': '.svelte'}.get(family, row['extension'])

    # --- CSS layer: styling emission + layout math.
    css_name = next((c for c in CSS_PRIORITY if c in chosen), None)
    css_row = dict(CSS.get(css_name, CSS['css']))
    if family in ('vue', 'svelte') and css_row['style'] != 'utilities':
        css_row['style'] = 'scoped'   # single-file component styles

    # --- Server pairing for the template layers. ``server`` is the runtime the
    # emitted server entry actually targets (per syntax: express/flask/laravel)
    # and is published in design-manifest.json's stackPlan. A separately
    # selected server is recorded in the selection but not generated yet, so
    # surface the mismatch instead of silently claiming it.
    server = row['server'] if structure in ('ejs', 'pug', 'jinja', 'blade') else ''
    extra_servers = sorted(s for s in chosen & SERVERS if s != server)
    if extra_servers:
        listed = ', '.join(f"'{s}'" for s in extra_servers)
        if server:
            notes.append(
                f"Server {listed} selected, but {structure} exports ship a "
                f"'{server}' entry; {listed} recorded in the manifest only.")
        else:
            notes.append(
                f"Server {listed} selected, but this stack ships no server "
                f"entry; {listed} recorded in the manifest only.")

    # --- Event & navigation emission rules.
    if family in ('react', 'vue', 'svelte'):
        events, navigation = 'props', 'router'
    elif structure in ('ejs', 'pug', 'jinja', 'blade'):
        events, navigation = 'helpers', 'routes'
    else:
        events, navigation = 'listeners', 'files'

    # Browser-delivered stacks have no build step: scripts referenced by a
    # browser must always be .js. TypeScript is reserved for component stacks
    # that compile it (React/Vue/Svelte). See the "no .ts in the browser"
    # contract in stack_registry.
    browser_delivered = family == 'html' or structure in ('ejs', 'pug', 'jinja', 'blade')
    script_extension = '.js' if browser_delivered or family not in ('react', 'vue', 'svelte') else ('.ts' if language == 'ts' else '.js')

    plan = {
        'family': family,
        'structure': structure,
        'syntax': row['syntax'],
        'extension': extension,
        'language': language,
        'scriptExtension': script_extension,
        'browserDelivered': browser_delivered,
        'layout': css_row['layout'],
        'style': css_row['style'],
        'events': events,
        'navigation': navigation,
        'server': server,
        'cssStack': [c for c in names if c in CSS],
        'jsStack': [j for j in names if j in FRAMEWORKS or j in LANGUAGES or j in SERVERS],
        'structureStack': [s for s in names if s in STRUCTURE or s in COMPONENT_STRUCTURE],
        'selected': names,
        'notes': notes,
        'cssLabel': css_row['label'],
    }
    return plan
