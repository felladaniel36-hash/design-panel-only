"""Characterization tests for prototype_actions: URL hygiene, cleaning, runtime."""

import html
import json

from design_editor import prototype_actions as pa


def test_web_url_keeps_https_with_path_and_query():
    url = 'https://example.com/path?a=1'
    assert pa.web_url(url) == url


def test_web_url_rejects_hostile_or_malformed_values():
    assert pa.web_url('javascript:alert(1)') == ''
    assert pa.web_url('data:text/html,<script>alert(1)</script>') == ''
    assert pa.web_url('https://ex\x00ample.com') == ''   # control char, ord < 32
    assert pa.web_url('http://user:pass@host') == ''
    assert pa.web_url('not a url') == ''
    assert pa.web_url(42) == ''


def test_clean_number_clamps_and_falls_back_to_base():
    spec = pa.FIELDS['duration']          # number, min 0, max 10000, base 300
    assert pa._clean(spec, 99999) == 10000
    assert pa._clean(spec, -5) == 0
    assert pa._clean(spec, 'soon') == 300.0


def test_clean_choice_keeps_valid_and_falls_back_on_invalid():
    spec = pa.FIELDS['linkTarget']        # choice, base 'new'
    assert pa._clean(spec, 'same') == 'same'
    assert pa._clean(spec, 'bogus') == 'new'


def test_clean_url_format_routes_through_web_url():
    spec = pa.FIELDS['url']
    assert pa._clean(spec, 'javascript:alert(1)') == ''
    assert pa._clean(spec, 'https://example.com/x') == 'https://example.com/x'


def test_clean_plain_text_truncated_to_500():
    assert len(pa._clean(pa.FIELDS['value'], 'x' * 600)) == 500


def test_event_data_valid_target_shape():
    obj = {'event': {'targetType': 'page', 'trigger': 'double-click',
                     'targetPageId': 'p2', 'duration': 50}}
    data = pa.event_data(obj)
    assert data['targetType'] == 'page'
    assert data['trigger'] == 'double-click'
    assert data['targetPageId'] == 'p2'
    assert data['duration'] == 50
    assert data['transition'] == 'instant'      # schema default applied


def test_event_data_unknown_target_type_is_empty():
    assert pa.event_data({'event': {'targetType': 'self-destruct'}}) == {}
    assert pa.event_data({'event': {}}) == {}
    assert pa.event_data({}) == {}


def test_event_data_invalid_trigger_falls_back_to_click():
    data = pa.event_data({'event': {'targetType': 'back', 'trigger': 'swipe'}})
    assert data['trigger'] == 'click'


def test_event_json_twin_wins_over_conflicting_event_dict():
    """ADR 0001: the JSON transport twin beats the canonical dict."""
    obj = {'event': {'targetType': 'back'},
           'eventJson': json.dumps({'targetType': 'page', 'trigger': 'key'})}
    data = pa.event_data(obj)
    assert data['targetType'] == 'page'
    assert data['trigger'] == 'key'


def test_attributes_encode_valid_event_as_escaped_json():
    obj = {'event': {'targetType': 'link', 'url': 'https://example.com/a?b=1',
                     'linkTarget': 'new'}}
    out = pa.attributes(obj)
    assert out.startswith(' data-prototype="')
    payload = out[len(' data-prototype="'):-1]
    assert '&' in payload and '"' not in payload   # JSON quotes are escaped
    decoded = json.loads(html.unescape(payload))
    assert decoded['targetType'] == 'link'
    assert decoded['url'] == 'https://example.com/a?b=1'


def test_attributes_empty_without_valid_event():
    assert pa.attributes({'event': {'targetType': 'nope'}}) == ''
    assert pa.attributes({}) == ''


def test_runtime_has_no_unreplaced_placeholders():
    for nav in ('files', 'router'):
        code = pa.runtime(nav)
        for token in ('ACTION_META', 'ITEM_SCOPED_META', 'VALUES_INIT', 'NAV_IMPL'):
            assert token not in code, (nav, token)


def test_runtime_nav_impl_differs_between_modes():
    files, router = pa.runtime('files'), pa.runtime('router')
    assert files != router
    assert 'window.PAGE_URLS' in files
    assert 'window.PAGE_URLS' not in router
    assert 'location.hash=next' in router
    assert 'location.hash=next' not in files


def test_runtime_page_urls_prefix():
    code = pa.runtime('files', page_urls={'page-1': 'pages/home/index.html'})
    assert code.startswith('window.PAGE_URLS={"page-1":"pages/home/index.html"};\n')


def test_runtime_constant_matches_runtime():
    assert pa.RUNTIME == pa.runtime()
