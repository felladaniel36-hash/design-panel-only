"""Characterization tests for wireframe_handoff: spec, attrs, field markup, report."""

from design_editor import wireframe_handoff as wf


def test_spec_unknown_or_invalid_profile_returns_empty():
    assert wf.spec({'handoff': {'profile': 'bogus', 'lines': 9}}) == {}
    assert wf.spec({'handoff': {'profile': 42}}) == {}
    assert wf.spec({}) == {}


def test_spec_valid_profile_fills_every_default():
    d = wf.spec({'handoff': {'profile': 'field'}})
    for key in wf.DEFAULTS['field']:
        assert key in d, key
    assert d['profile'] == 'field'
    assert d['fieldType'] == 'text'
    assert d['fieldState'] == 'editable'
    assert d['required'] is False
    assert d['limit'] == 0
    assert d['main'] is False
    assert d['order'] == 0
    assert d['notes'] == ''


def test_spec_int_fields_clamp_into_limit_range():
    up = wf.spec({'handoff': {'profile': 'breadcrumb', 'lines': 99}})
    assert up['lines'] == 12                       # LIMIT['lines'] = (0, 12)
    down = wf.spec({'handoff': {'profile': 'breadcrumb', 'lines': -5}})
    assert down['lines'] == 0
    bad = wf.spec({'handoff': {'profile': 'breadcrumb', 'lines': 'many'}})
    assert bad['lines'] == 1                       # DEFAULTS breadcrumb lines=1


def test_spec_strings_are_stripped_and_capped():
    d = wf.spec({'handoff': {'profile': 'field', 'placeholder': '  hi  '}})
    assert d['placeholder'] == 'hi'
    long = wf.spec({'handoff': {'profile': 'field', 'error': 'x' * 2000}})
    assert len(long['error']) == 1800


def test_spec_enum_value_outside_options_falls_back():
    d = wf.spec({'handoff': {'profile': 'breadcrumb', 'truncate': 'bogus'}})
    assert d['truncate'] == 'clamp'                # DEFAULTS breadcrumb truncate


def test_spec_media_url_routes_through_web_url():
    bad = wf.spec({'handoff': {'profile': 'media',
                               'url': 'javascript:alert(1)'}})
    assert bad['url'] == ''
    good = wf.spec({'handoff': {'profile': 'media',
                                'url': 'https://cdn.example.com/a.png'}})
    assert good['url'] == 'https://cdn.example.com/a.png'


def test_attrs_reflect_spec_and_empty_spec_is_empty():
    assert ' data-handoff="' in wf.attrs({'handoff': {'profile': 'toast'}})
    assert wf.attrs({}) == ''


def test_field_markup_empty_for_non_field_profile():
    assert wf.field_markup({'handoff': {'profile': 'modal'}}, 'p1') == ''
    assert wf.field_markup({}, 'p1') == ''


def test_field_markup_renders_label_input_required_and_maxlength():
    obj = {'uid': 'n1', 'label': 'Email',
           'handoff': {'profile': 'field', 'required': True, 'limit': 40}}
    out = wf.field_markup(obj, 'p1')
    assert '<label for="wire-field-p1-n1">Email</label>' in out
    assert '<input type="text"' in out
    assert ' required' in out
    assert 'maxlength="40"' in out
    assert '<textarea' not in out


def test_field_markup_control_kind_and_states():
    base = {'uid': 'n1', 'label': 'Note'}
    textarea = wf.field_markup(
        dict(base, handoff={'profile': 'field', 'fieldType': 'textarea'}), 'p1')
    assert '<textarea ' in textarea and '<input' not in textarea

    ro = wf.field_markup(
        dict(base, handoff={'profile': 'field', 'fieldState': 'read-only'}), 'p1')
    assert ' readonly' in ro
    dis = wf.field_markup(
        dict(base, handoff={'profile': 'field', 'fieldState': 'disabled'}), 'p1')
    assert ' disabled' in dis
    err = wf.field_markup(
        dict(base, handoff={'profile': 'field', 'fieldState': 'error'}), 'p1')
    assert 'aria-invalid="true"' in err

    # maxlength is skipped only for number fields with no mask.
    num = wf.field_markup(
        dict(base, handoff={'profile': 'field', 'fieldType': 'number',
                            'mask': 'none', 'limit': 50}), 'p1')
    assert 'maxlength' not in num
    assert '<input type="number"' in num


def test_field_markup_escapes_hostile_label_and_placeholder():
    obj = {'uid': 'n1', 'label': '<script>alert(1)</script>',
           'handoff': {'profile': 'field',
                       'placeholder': '"><img src=x onerror=alert(1)>'}}
    out = wf.field_markup(obj, 'p1')
    assert '<script>' not in out
    assert '&lt;script&gt;' in out
    assert '<img' not in out
    assert '&quot;&gt;' in out


def test_report_contains_title_and_page_names():
    pages = [{'id': 'p1', 'name': 'Home', 'width': 1440, 'height': 810,
              'nodes': []},
             {'id': 'p2', 'name': 'Pricing', 'width': 1440, 'height': 810,
              'nodes': []}]
    out = wf.report('My Spec', pages)
    assert isinstance(out, str)
    assert 'My Spec' in out
    assert '<h2>Home</h2>' in out
    assert '<h2>Pricing</h2>' in out
