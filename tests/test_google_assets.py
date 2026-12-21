"""Characterization tests for design_editor.google_assets (Step 11)."""
import pytest

from design_editor.google_assets import (
    font_catalog,
    font_css_url,
    font_variant,
    normalize_symbol,
    symbol_source_url,
    symbol_url,
    template_symbols,
    ttf_url,
)


def test_symbol_urls_match_source_forms():
    assert symbol_url('home') == (
        'https://fonts.gstatic.com/s/i/short-term/release/'
        'materialsymbolsoutlined/home/default/24px.svg')
    assert symbol_source_url('home') == (
        'https://raw.githubusercontent.com/google/material-design-icons/master/'
        'symbols/web/home/materialsymbolsoutlined/home_24px.svg')


def test_symbol_name_fullmatch_contract():
    for bad in ['Home', 'home icon', '-home', '', 'home/../x']:
        with pytest.raises(ValueError, match='Invalid symbol name'):
            symbol_url(bad)
        with pytest.raises(ValueError, match='Invalid symbol name'):
            symbol_source_url(bad)


def test_catalogs_are_non_empty_and_cached():
    fonts = font_catalog()
    symbols = template_symbols()
    assert isinstance(fonts, dict) and fonts
    assert isinstance(symbols, dict) and symbols
    # lru_cache(maxsize=1) hands back the identical object on every call.
    assert font_catalog() is fonts
    assert template_symbols() is symbols


def test_font_css_url_exact_encodings():
    # urlencode({'family': ..., 'display': 'swap'}) as the source builds it:
    # ':' -> %3A, '@' -> %40, ',' -> %2C (quote_plus, safe letters/digits only).
    assert font_css_url('Roboto') == (
        'https://fonts.googleapis.com/css2?family=Roboto&display=swap')
    assert font_css_url('Roboto', 400) == (
        'https://fonts.googleapis.com/css2?family=Roboto%3Awght%40400&display=swap')
    assert font_css_url('Roboto', 400, True) == (
        'https://fonts.googleapis.com/css2?family=Roboto%3Aital%2Cwght%401%2C400&display=swap')


def test_font_css_url_unknown_family():
    with pytest.raises(ValueError, match='Unknown Google Font family'):
        font_css_url('Definitely Not A Font')


def test_font_variant_exact_weight_wins():
    assert font_variant('Roboto', 700, False) == (700, False)
    # style is the primary key: the italic twin beats the upright at equal distance
    assert font_variant('Roboto', 401, True) == (400, True)


def test_font_variant_tie_keeps_catalog_order():
    # 450 is equidistant from 400 and 500; min() keeps the earlier catalog entry.
    assert font_variant('Roboto', 450, False) == (400, False)


def test_font_variant_style_beats_weight_proximity():
    # Bona Nova has upright 400/700 but italic only 400i: the style match at
    # distance 300 outranks the weight-exact upright 700 (mismatch, distance 0).
    assert font_variant('Bona Nova', 700, True) == (400, True)


def test_font_variant_unknown_family():
    with pytest.raises(ValueError, match='Unknown Google Font family'):
        font_variant('Definitely Not A Font', 400, False)


def test_ttf_url_accepts_gstatic_ttf():
    css = "@font-face { src: url(https://fonts.gstatic.com/s/roboto/v30/Roboto-Regular.ttf) format('truetype') }"
    assert ttf_url(css) == 'https://fonts.gstatic.com/s/roboto/v30/Roboto-Regular.ttf'


def test_ttf_url_rejects_scheme_host_extension_and_missing():
    with pytest.raises(ValueError):  # http:// instead of https://
        ttf_url('src: url(http://fonts.gstatic.com/s/x.ttf)')
    with pytest.raises(ValueError):  # wrong host
        ttf_url('src: url(https://example.com/x.ttf)')
    with pytest.raises(ValueError):  # extension whitelist: .ttf/.otf only
        ttf_url('src: url(https://fonts.gstatic.com/s/x.woff2)')
    with pytest.raises(ValueError):  # no url() at all
        ttf_url('body { color: red }')


def test_normalize_symbol_simple_24():
    out = normalize_symbol('<svg viewBox="0 0 24 24"><path d="M0 0h24v24H0z"/></svg>')
    assert out.startswith('<path fill="currentColor" d="')
    assert out.endswith('"/>')


def test_normalize_symbol_scales_48_into_24_space():
    out = normalize_symbol('<svg viewBox="0 0 48 48"><path d="M24 24 L48 48"/></svg>')
    # source formula: (z - origin) * 24 / size -> (24-0)*24/48 = 12, (48-0)*24/48 = 24
    assert '12.00000 12.00000' in out
    assert '24.00000 24.00000' in out


def test_normalize_symbol_arc_becomes_cubics():
    out = normalize_symbol('<svg viewBox="0 0 24 24"><path d="M0 12 A12 12 0 0 1 24 12 Z"/></svg>')
    assert 'C' in out.split('d="', 1)[1]


def test_normalize_symbol_rejects_hostile_inputs():
    cases = [
        '<!DOCTYPE svg><svg viewBox="0 0 24 24"><path d="M0 0h24v24H0z"/></svg>',  # doctype
        '<svg viewBox="0 0 24 24"><g><path d="M0 0h24v24H0z"/></g></svg>',         # <g> child
        '<svg viewBox="0 0 24 24"><path transform="scale(2)" d="M0 0h24v24H0z"/></svg>',  # transform
        '<svg viewBox="0 0 0 24"><path d="M0 0h12v12H0z"/></svg>',                  # zero-width viewBox
        '<svg viewBox="0 0 24 24"><path d=""/></svg>',                              # empty path data
    ]
    for svg in cases:
        with pytest.raises(ValueError):
            normalize_symbol(svg)
