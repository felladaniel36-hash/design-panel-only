"""Characterization tests for stack_templates: pages, app shells, templates."""

import shutil
import subprocess

import pytest

from design_editor import stack_templates as st

NODE_MISSING = shutil.which('node') is None


def test_html_page_contains_title_css_script_and_module_flag():
    page = st.html_page('My <Title>', 'styles/home.css', '<main>Hi</main>',
                        'scripts/home.js', module_script=True)
    assert '<title>My &lt;Title&gt;</title>' in page
    assert 'href="styles/home.css"' in page
    assert 'src="scripts/home.js"' in page
    assert '<script type="module" src="scripts/home.js"></script>' in page

    plain = st.html_page('T', 'a.css', 'B', 'a.js')
    assert 'type="module"' not in plain
    assert '<script src="a.js"></script>' in plain


def test_index_page_links_every_page_row():
    rows = [{'file': 'home.html', 'name': 'Home'},
            {'file': 'pricing.html', 'name': 'Pricing <b>&</b>'}]
    page = st.index_page('Demo', rows)
    assert 'href="pages/home.html"' in page
    assert 'href="pages/pricing.html"' in page
    assert page.count('<li>') == 2
    assert 'Pricing &lt;b&gt;&amp;&lt;/b&gt;' in page   # name is escaped


def test_express_app_structure_and_node_check(tmp_path):
    if NODE_MISSING:
        pytest.fail('node is required in CI but was not found on PATH')
    rows = [{'slug': 'home', 'name': 'Home'}, {'slug': 'pricing', 'name': 'Pricing'}]
    src = st.express_app('Demo', rows, '.js', 'ejs')
    assert "require('express')" in src
    assert "app.set('view engine', 'ejs')" in src
    assert "app.get('/home'" in src
    assert "app.get('/pricing'" in src
    assert "res.redirect('/home')" in src
    assert 'app.listen(process.env.PORT || 3000)' in src
    target = tmp_path / 'app.js'
    target.write_text(src, encoding='utf-8')
    result = subprocess.run(['node', '--check', str(target)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_flask_app_structure():
    src = st.flask_app('Demo', [{'slug': 'home', 'name': 'Home'}])
    assert 'from flask import Flask' in src
    assert "@app.route('/home')" in src
    assert "render_template('pages/home.jinja2')" in src
    assert 'def index():' in src


def test_flask_app_digit_leading_slug_gets_valid_view_name():
    """Regression gate: '2nd-landing' must compile as valid Python."""
    src = st.flask_app('X', [{'slug': '2nd-landing', 'name': '2nd'}])
    assert 'def page_2nd_landing():' in src
    assert "@app.route('/2nd-landing')" in src      # the URL must not change
    compile(src, 'app.py', 'exec')                  # SyntaxError fails here


def test_flask_app_normal_slug_view_name_and_compile():
    src = st.flask_app('X', [{'slug': 'home', 'name': 'Home'}])
    assert 'def home():' in src
    compile(src, 'app.py', 'exec')


def test_flask_app_all_digit_slug_gets_prefixed_view_name():
    src = st.flask_app('X', [{'slug': '2024', 'name': '2024'}])
    assert 'def page_2024():' in src
    assert "@app.route('/2024')" in src
    compile(src, 'app.py', 'exec')


def test_laravel_routes_contains_php_and_route_guards():
    rows = [{'slug': 'home', 'name': 'Home'}, {'slug': 'pricing', 'name': 'Pricing'}]
    src = st.laravel_routes(rows)
    assert src.startswith('<?php')
    assert "Route::get('/home'" in src
    assert "Route::get('/pricing'" in src


def test_template_pages_embed_body_and_asset_hrefs():
    body = '<main>Hello</main>'
    ejs = st.ejs_page('Home', body, 'styles/home.css', 'scripts/home.js')
    assert body in ejs
    assert 'styles/home.css' in ejs
    assert 'scripts/home.js' in ejs

    jinja = st.jinja_page('Home', body, 'styles/home.css', 'scripts/home.js')
    assert body in jinja
    assert "filename='styles/home.css'" in jinja
    assert "filename='scripts/home.js'" in jinja
    assert "{% extends 'base.jinja2' %}" in jinja

    blade = st.blade_page('Home', body, 'styles/home.css', 'scripts/home.js')
    assert body in blade
    assert "asset('styles/home.css')" in blade
    assert "asset('scripts/home.js')" in blade


def test_pug_page_extends_layout_with_block_content():
    # pug_page runs the body through to_pug(), so only the shell is asserted.
    page = st.pug_page('<div class="x">Hi</div>')
    assert page.startswith('extends ../layout')
    assert 'block content' in page


def test_component_runtime_wraps_scripts_and_returns_cleanup():
    runtime = st.component_runtime(['document.addEventListener("click", fn);'])
    assert 'export function startInteractions()' in runtime
    assert 'document.addEventListener("click", fn);' in runtime
    assert 'removeEventListener' in runtime
    assert 'finally' in runtime


def test_react_page_imports_and_component_skeleton():
    page = st.react_page('HomePage', 'styles/home.css', 'runtime/home.js',
                         '<div>Hi</div>')
    assert "import { useEffect } from 'react';" in page
    assert "import 'styles/home.css';" in page
    assert "import { startInteractions } from 'runtime/home.js';" in page
    assert 'export default function HomePage()' in page
    assert '<div>Hi</div>' in page
    assert 'const stop = startInteractions();' in page

    typed = st.react_page('HomePage', 'a.css', 'r.js', '<p>x</p>', typed=True)
    assert 'const stop: () => void = startInteractions();' in typed
