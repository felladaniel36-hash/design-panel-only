"""Direct tests for the pure markup/CSS transforms (no file I/O)."""
from design_editor import stack_markup as m


def test_slugify_is_url_safe_and_falls_back():
    assert m.slugify('Hello World!') == 'hello-world'
    assert m.slugify('!!!', 'fallback') == 'fallback'


def test_component_name_is_pascal_case():
    assert m.component_name('about us') == 'AboutUs'


def test_unique_list_suffixes_duplicates():
    assert m.unique_list(['a', 'a', 'b']) == ['a', 'a-2', 'b']


def test_to_jsx_turns_class_into_classname():
    assert 'className="x"' in m.to_jsx('<div class="x"></div>')


def test_to_pug_has_no_closing_tags():
    out = m.to_pug('<div><p>hi</p></div>')
    assert '</' not in out and '| hi' in out and 'p' in out


def test_scope_css_prefixes_selectors():
    css = '.a { color: red; }'
    assert '.scope .a' in m.scope_css(css, '.scope')
