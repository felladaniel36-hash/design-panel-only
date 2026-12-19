"""Export pipeline: browser script contract, determinism, emitted JS validity."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from design_editor import stack_export

from helpers import design

STACKS = [
    'HTML + CSS + JavaScript',
    'HTML + TypeScript',
    'EJS + TypeScript',
    'React + TypeScript',
    'Vue + Sass (SCSS)',
    'Svelte + Tailwind CSS',
]


def _export(tmp_path, stack, name='Demo'):
    """write_folder creates ``folder/<project-slug>/``; return that root."""
    d = design(stack=stack)
    count = stack_export.write_folder(tmp_path, name, d)
    return tmp_path / name.lower(), count


@pytest.mark.parametrize('stack', STACKS)
def test_export_writes_expected_folders(tmp_path, stack):
    root, count = _export(tmp_path, stack)
    assert count > 0
    assert (root / 'design-manifest.json').is_file()
    assert (root / 'README.md').is_file()


@pytest.mark.parametrize('stack', STACKS)
def test_browser_delivered_stacks_reference_js_not_ts(tmp_path, stack):
    """Contract: a browser never loads a .ts file."""
    root, _ = _export(tmp_path, stack)
    offenders = []
    for path in root.rglob('*'):
        if path.suffix not in ('.html', '.ejs', '.jinja2', '.blade.php', '.pug', '.js'):
            continue
        text = path.read_text(encoding='utf-8')
        if '.ts' in text and ('script' in text or 'src=' in text):
            for token in ('.ts"', ".ts'", '.ts)', '.ts '):
                if token in text:
                    offenders.append((path.name, token))
    assert not offenders, f'{stack} references TypeScript in the browser: {offenders}'


def test_html_typescript_stack_emits_js_script(tmp_path):
    root, _ = _export(tmp_path, 'HTML + TypeScript')
    page = next(root.rglob('pages/**/index.html'))
    text = page.read_text()
    assert 'scripts.js' in text or 'home.js' in text
    assert '.ts' not in text


def test_html_family_uses_page_folders(tmp_path):
    """Each page is a self-contained folder with a shared token sheet."""
    root, _ = _export(tmp_path, 'HTML + CSS + JavaScript')
    assert (root / 'styles' / 'tokens.css').is_file()
    page_dir = root / 'pages' / 'home'
    assert (page_dir / 'index.html').is_file()
    assert (page_dir / 'styles.css').is_file()
    assert (page_dir / 'scripts.js').is_file()
    document = (page_dir / 'index.html').read_text()
    assert '../../styles/tokens.css' in document
    # Motion keyframes live in the shared sheet, not the page sheet.
    assert '@keyframes' in (root / 'styles' / 'tokens.css').read_text()
    assert '@keyframes' not in (page_dir / 'styles.css').read_text()
    # The index links into the page folders.
    assert 'pages/home/index.html' in (root / 'index.html').read_text()


def test_repeated_exports_are_byte_identical(tmp_path):
    d = design()
    first, second = tmp_path / 'a', tmp_path / 'b'
    stack_export.write_folder(first, 'Demo', d)
    stack_export.write_folder(second, 'Demo', d)
    a, b = first / 'Demo', second / 'Demo'
    files_a = sorted(p.relative_to(a) for p in a.rglob('*') if p.is_file())
    files_b = sorted(p.relative_to(b) for p in b.rglob('*') if p.is_file())
    assert files_a == files_b
    for rel in files_a:
        assert (a / rel).read_bytes() == (b / rel).read_bytes(), rel


# In CI (GITHUB_ACTIONS / CI set) a missing Node is a failure, never a silent skip.
NODE_REQUIRED = bool(os.environ.get('CI') or os.environ.get('GITHUB_ACTIONS'))
NODE_MISSING = shutil.which('node') is None


@pytest.mark.skipif(NODE_MISSING and not NODE_REQUIRED, reason='node not installed (set CI=1 to require it)')
@pytest.mark.parametrize('stack', STACKS)
def test_emitted_js_parses_with_node(tmp_path, stack):
    if NODE_MISSING:
        pytest.fail('node is required in CI but was not found on PATH')
    root, _ = _export(tmp_path, stack)
    js_files = sorted(root.rglob('*.js'))
    assert js_files, f'{stack} emitted no .js files'
    for path in js_files:
        result = subprocess.run(['node', '--check', str(path)],
                                capture_output=True, text=True)
        assert result.returncode == 0, f'{path}: {result.stderr}'


def test_manifest_records_stack_and_pages(tmp_path):
    root, _ = _export(tmp_path, 'HTML + CSS + JavaScript')
    manifest = json.loads((root / 'design-manifest.json').read_text())
    assert manifest['project'] == 'Demo'
    assert manifest['stack'] == ['html', 'css', 'javascript']
    assert manifest['exportFamily'] == 'html'
    assert manifest['pages'][0]['name'] == 'Home'
    assert manifest['canvas']['columnWidth'] > 0


def test_static_no_js_mode_is_recorded_in_manifest_and_readme(tmp_path):
    d = design(stack='HTML + CSS + JavaScript')
    d['static_no_js'] = True
    stack_export.write_folder(tmp_path, 'Demo', d)
    root = tmp_path / 'demo'
    manifest = json.loads((root / 'design-manifest.json').read_text())
    assert manifest['staticNoJs'] is True
    assert manifest['exportMode'] == 'static_no_js'
    assert manifest['tier'] == 'baseline'
    readme = (root / 'README.md').read_text()
    assert 'Static / no-JS mode' in readme
    assert 'baseline' in readme


def test_standard_mode_readme_states_interactions(tmp_path):
    root, _ = _export(tmp_path, 'HTML + CSS + JavaScript')
    readme = (root / 'README.md').read_text()
    assert 'Export capability: **full**' in readme
    assert 'Standard mode' in readme


def test_mobile_export_uses_390px_viewport(tmp_path):
    d = design(mobile=True, page_width=390, page_height=844)
    stack_export.write_folder(tmp_path, 'Mobile', d)
    manifest = json.loads((tmp_path / 'mobile' / 'design-manifest.json').read_text())
    assert '390' in json.dumps(manifest)
