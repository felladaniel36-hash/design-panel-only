"""Framework and template page generators (React/Vue/Svelte, EJS/Pug/Jinja/Blade,
Express/Flask/Laravel shells).

Each function returns source text. ``stack_export.write_folder`` decides which
files to write and where.
"""
import html
import json

from .stack_markup import (
    to_pug,
)

def react_page(component, css_href, runtime_href, body, typed=False):
    typed_stop = 'const stop: () => void = startInteractions();' if typed else 'const stop = startInteractions();'
    return ("import { useEffect } from 'react';\n"
            f"import '{css_href}';\n"
            f"import {{ startInteractions }} from '{runtime_href}';\n\n"
            f"export default function {component}() {{\n"
            "  useEffect(() => {\n"
            f"    {typed_stop}\n"
            "    return stop;\n"
            "  }, []);\n"
            "  return (\n    <>\n" + body + "\n    </>\n  );\n}\n")


def vue_page(css_href, runtime_href, body):
    return ("<template>\n" + body + "\n</template>\n\n"
            "<script setup>\n"
            "import { onBeforeUnmount, onMounted } from 'vue';\n"
            f"import '{css_href}';\n"
            f"import {{ startInteractions }} from '{runtime_href}';\n\n"
            "let stop = null;\n"
            "onMounted(() => { stop = startInteractions(); });\n"
            "onBeforeUnmount(() => { if (stop) stop(); });\n"
            "</script>\n")


def svelte_page(css_href, runtime_href, body):
    return ("<script>\n"
            "  import { onMount } from 'svelte';\n"
            f"  import '{css_href}';\n"
            f"  import {{ startInteractions }} from '{runtime_href}';\n\n"
            "  onMount(() => startInteractions());\n"
            "</script>\n\n" + body + "\n")


def html_page(head_title, css_href, body, script_href, module_script=False):
    if script_href.endswith('.ts'):
        raise ValueError('browser-delivered HTML must reference .js, not .ts: '
                         + script_href)
    tag = (f'<script type="module" src="{script_href}"></script>' if module_script
           else f'<script src="{script_href}"></script>')
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{html.escape(head_title)}</title>\n"
            f"<link rel=\"stylesheet\" href=\"{css_href}\">\n"
            "</head>\n<body>\n" + body + "\n"
            f"{tag}\n</body>\n</html>\n")


def index_page(title, page_rows):
    links = '\n'.join(
        f'    <li><a href="pages/{row["file"]}">{html.escape(row["name"])}</a></li>'
        for row in page_rows)
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{html.escape(title)} — pages</title>\n"
            "<style>body{font:16px system-ui,sans-serif;max-width:40rem;margin:3rem auto;padding:0 1.5rem}"
            "a{color:#1d4ed8;text-decoration:none}a:hover{text-decoration:underline}li{margin:.4rem 0}</style>\n"
            "</head>\n<body>\n"
            f"  <h1>{html.escape(title)}</h1>\n  <p>Exported pages:</p>\n  <ul>\n{links}\n  </ul>\n</body>\n</html>\n")


APP_REACT = """import { useEffect, useState } from 'react';
{PAGE_IMPORTS}

const PAGES = {PAGE_MAP};

export default function App() {
  const current = () => (location.hash.slice(1) || '{FIRST_ID}');
  const [page, setPage] = useState(current);
  useEffect(() => {
    const onHash = () => setPage(current());
    addEventListener('hashchange', onHash);
    return () => removeEventListener('hashchange', onHash);
  }, []);
  const Current = PAGES[page] || PAGES['{FIRST_ID}'];
  return <Current />;
}
"""

APP_VUE = """<template>
  <component :is="PAGES[page] || PAGES['{FIRST_ID}']" />
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
{PAGE_IMPORTS}

const PAGES = {PAGE_MAP};
const current = () => (location.hash.slice(1) || '{FIRST_ID}');
const page = ref(current());
const onHash = () => { page.value = current(); };
onMounted(() => addEventListener('hashchange', onHash));
onBeforeUnmount(() => removeEventListener('hashchange', onHash));
</script>
"""

APP_SVELTE = """<script>
  import { onMount } from 'svelte';
{PAGE_IMPORTS}

  const PAGES = {PAGE_MAP};
  const current = () => (location.hash.slice(1) || '{FIRST_ID}');
  let page = current();
  onMount(() => {
    const onHash = () => { page = current(); };
    addEventListener('hashchange', onHash);
    return () => removeEventListener('hashchange', onHash);
  });
</script>

<svelte:component this={PAGES[page] || PAGES['{FIRST_ID}']} />
"""


def _entry_file(family, app_ext='.jsx'):
    return f'src/main{app_ext}' if family == 'react' else 'src/main.js'


def _main_js(family, app_ext='.jsx'):
    if family == 'react':
        return ("import { createRoot } from 'react-dom/client';\n"
                f"import App from './App{app_ext}';\n\n"
                "createRoot(document.getElementById('app')).render(<App />);\n")
    if family == 'vue':
        return ("import { createApp } from 'vue';\n"
                "import App from './App.vue';\n\n"
                "createApp(App).mount('#app');\n")
    return ("import { mount } from 'svelte';\n"
            "import App from './App.svelte';\n\n"
            "mount(App, { target: document.getElementById('app') });\n")


def _app_index_html(title, entry):
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{html.escape(title)}</title>\n</head>\n<body>\n"
            "<div id=\"app\"></div>\n"
            f"<script type=\"module\" src=\"/{entry}\"></script>\n</body>\n</html>\n")


def component_runtime(scripts):
    """Wrap a page's scripts in a start function for a mounted component.

    The returned cleanup removes every listener the scripts add, so switching
    pages in the hash router does not stack up handlers.
    """
    blocks = []
    for code in scripts:
        blocks.append('    {\n' + '\n'.join('    ' + line for line in code.strip('\n').split('\n')) + '\n    }')
    body = '\n'.join(blocks)
    return (
        "// Page runtime extracted from the design export. Call startInteractions() after the\n"
        "// page mounts; it returns a cleanup function that removes the listeners it added.\n"
        "export function startInteractions() {\n"
        "  const added = [];\n"
        "  const docAdd = document.addEventListener;\n"
        "  const winAdd = window.addEventListener;\n"
        "  const record = (target, add) => (type, fn, options) => {\n"
        "    added.push([target, type, fn, options]);\n"
        "    add.call(target, type, fn, options);\n"
        "  };\n"
        "  document.addEventListener = record(document, docAdd);\n"
        "  window.addEventListener = record(window, winAdd);\n"
        "  try {\n" + body + "\n  } finally {\n"
        "    delete document.addEventListener;\n"
        "    delete window.addEventListener;\n"
        "  }\n"
        "  return () => {\n"
        "    for (const [target, type, fn, options] of added) {\n"
        "      try { target.removeEventListener(type, fn, options); } catch (e) {}\n"
        "    }\n"
        "  };\n"
        "}\n")


# --------------------------------------------------------------------------
# Template-layer emitters (EJS / Pug / Jinja / Blade)
# --------------------------------------------------------------------------

def ejs_head():
    # NOTE: the script tag itself lives in foot.ejs via ``<%= script %>``; it
    # must never emit a .ts href (see html_page contract).
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<title><%= title %></title>\n<link rel=\"stylesheet\" href=\"<%= css %>\">\n</head>\n<body>\n")


def ejs_page(title, body, css_href, script_href):
    return (f"<%- include('../partials/head', {{ title: {json.dumps(title)}, css: {json.dumps(css_href)} }}) %>\n"
            + body + "\n"
            f"<%- include('../partials/foot', {{ script: {json.dumps(script_href)} }}) %>\n")


def pug_layout():
    return ("doctype html\nhtml(lang=\"en\")\n  head\n    meta(charset=\"utf-8\")\n"
            "    meta(name=\"viewport\" content=\"width=device-width, initial-scale=1\")\n"
            "    title= title\n    link(rel=\"stylesheet\" href=css)\n"
            "  body\n    block content\n    script(src=script)\n")


def pug_page(body):
    return "extends ../layout\n\nblock content\n" + to_pug(body, depth=1) + "\n"


def jinja_layout():
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<title>{% block title %}{% endblock %}</title>\n"
            "{% block styles %}{% endblock %}\n</head>\n<body>\n"
            "{% block content %}{% endblock %}\n"
            "{% block scripts %}{% endblock %}\n</body>\n</html>\n")


def jinja_page(title, body, css_href, script_href):
    return (f"{{% extends 'base.jinja2' %}}\n{{% block title %}}{html.escape(title)}{{% endblock %}}\n"
            f"{{% block styles %}}<link rel=\"stylesheet\" href=\"{{{{ url_for('static', filename='{css_href}') }}}}\">{{% endblock %}}\n"
            f"{{% block content %}}\n{body}\n{{% endblock %}}\n"
            f"{{% block scripts %}}<script src=\"{{{{ url_for('static', filename='{script_href}') }}}}\"></script>{{% endblock %}}\n")


def blade_layout():
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<title>@yield('title')</title>\n@yield('styles')\n</head>\n<body>\n"
            "@yield('content')\n@yield('scripts')\n</body>\n</html>\n")


def blade_page(title, body, css_href, script_href):
    return ("@extends('layouts.base')\n"
            f"@section('title', {json.dumps(title)})\n"
            f"@section('styles')<link rel=\"stylesheet\" href=\"{{{{ asset('{css_href}') }}}}\">@endsection\n"
            f"@section('content')\n{body}\n@endsection\n"
            f"@section('scripts')<script src=\"{{{{ asset('{script_href}') }}}}\"></script>@endsection\n")


def express_app(title, page_rows, script_ext='.js', engine='ejs'):
    routes = '\n'.join(
        f"app.get('/{row['slug']}', (req, res) => res.render({json.dumps('pages/' + row['slug'])}, "
        f"{{ title: {json.dumps(title + ' — ' + row['name'])}, css: {json.dumps('/styles/' + row['slug'] + '.css')}, "
        f"script: {json.dumps('/scripts/' + row['slug'] + script_ext)} }}));"
        for row in page_rows)
    first = page_rows[0]['slug'] if page_rows else ''
    return ("// Express entry point for the exported template views.\n"
            "const express = require('express');\n"
            "const app = express();\n"
            f"app.set('view engine', '{engine}');\n"
            "app.use(express.static('public'));\n"
            f"app.get('/', (req, res) => res.redirect('/{first}'));\n"
            f"{routes}\n"
            "app.listen(process.env.PORT || 3000);\n")


def express_package_json(name, engine='ejs'):
    """npm manifest so the bundled Express entry runs after one install."""
    pkg = {
        'name': name,
        'version': '1.0.0',
        'private': True,
        'scripts': {'start': 'node app.js'},
        'dependencies': {'express': '^4.21.2', engine: '^3.1.10' if engine == 'ejs' else '^3.0.3'},
    }
    return json.dumps(pkg, indent=2) + '\n'


def flask_app(title, page_rows, script_ext='.js'):
    def view_name(slug):
        name = slug.replace('-', '_')
        # Python identifiers may not start with a digit; page slugs may.
        return f'page_{name}' if name[0].isdigit() else name
    routes = '\n\n'.join(
        f"@app.route('/{row['slug']}')\ndef {view_name(row['slug'])}():\n"
        f"    return render_template('pages/{row['slug']}.jinja2')"
        for row in page_rows)
    first = page_rows[0]['slug'] if page_rows else ''
    return ("# Flask entry point for the exported Jinja views.\n"
            "from flask import Flask, redirect, render_template\n\n"
            "app = Flask(__name__, static_folder='public')\n\n"
            f"@app.route('/')\ndef index():\n    return redirect('/{first}')\n\n"
            f"{routes}\n\n"
            "if __name__ == '__main__':\n    app.run(debug=True)\n")


def laravel_routes(page_rows):
    routes = '\n'.join(
        f"Route::get('/{row['slug']}', function () {{ return view('pages.{row['slug']}'); }});"
        for row in page_rows)
    return ("<?php\n// Laravel routes for the exported Blade views.\n"
            "use Illuminate\\Support\\Facades\\Route;\n\n"
            f"{routes}\n")


# --------------------------------------------------------------------------
# The exported README (written for developers and AI agents)
# --------------------------------------------------------------------------
