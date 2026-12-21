"""Characterization tests for asset_format: SVG sanitize, icon wrap, geometry."""

import pytest

from design_editor import asset_format as af

MINIMAL = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0h24v24H0z"/></svg>'


def test_sanitize_returns_markup_for_valid_minimal_svg():
    out = af.sanitize(MINIMAL)
    assert isinstance(out, str)
    assert out == '<path d="M0 0h24v24H0z"/>'


def test_sanitize_rejects_doctype_and_markup_declarations():
    with pytest.raises(ValueError, match='Invalid icon document'):
        af.sanitize('<!DOCTYPE svg><svg/>')
    with pytest.raises(ValueError, match='Invalid icon document'):
        af.sanitize('<svg><!ENTITY x "y"/></svg>')


def test_sanitize_rejects_non_svg_root():
    with pytest.raises(ValueError, match='Expected SVG'):
        af.sanitize('<html><path d="M0 0"/></html>')


def test_sanitize_rejects_nested_child_elements():
    with pytest.raises(ValueError, match='Unsupported icon geometry'):
        af.sanitize('<svg xmlns="http://www.w3.org/2000/svg">'
                    '<g><path d="M0 0"/></g></svg>')


def test_sanitize_rejects_forbidden_attributes():
    with pytest.raises(ValueError, match='Unsupported icon attribute'):
        af.sanitize('<svg xmlns="http://www.w3.org/2000/svg">'
                    '<path d="M0 0" onclick="steal()"/></svg>')


def test_sanitize_rejects_oversized_source():
    with pytest.raises(ValueError, match='Invalid icon document'):
        af.sanitize('<svg>' + 'a' * 32000 + '</svg>')


def test_sanitize_preserves_currentcolor_fill():
    out = af.sanitize('<svg xmlns="http://www.w3.org/2000/svg">'
                      '<circle cx="12" cy="12" r="6" fill="currentColor"/></svg>')
    assert 'fill="currentColor"' in out


def test_svg_icon_color_fallback_and_stroke_clamp():
    out = af.svg_icon('<path d="M0 0"/>', 'red', 999)
    assert 'color="#000000"' in out                # invalid colour falls back
    assert 'stroke-width="144"' in out             # 999 clamps to 144
    assert 'viewBox="0 0 24 24"' in out
    assert 'aria-hidden="true"' in out

    keep = af.svg_icon('<path d="M0 0"/>', '#FF8800', 2)
    assert 'color="#FF8800"' in keep
    assert 'stroke-width="2.0"' in keep


def test_geometry_path_happy_path():
    assert af.geometry_path('<path d="M1 1 L2 2"/>') == 'M1 1 L2 2'


def test_geometry_path_rejects_non_allowlisted_source():
    with pytest.raises(ValueError):
        af.geometry_path('<script>alert(1)</script>')
