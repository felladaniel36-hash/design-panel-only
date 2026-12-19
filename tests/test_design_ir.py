"""design_ir: normalized IR, viewport-aware grid math, manifest."""

import pytest

from design_editor import design_ir
from design_editor import stack_registry as sr

from helpers import design


def test_desktop_reference_grid_is_unchanged():
    params = design_ir.grid_params(1440)
    assert params['columns'] == 12
    assert params['gutter'] == 32
    assert params['padding'] == 80
    assert params['columnWidth'] == pytest.approx(77.33, abs=0.01)


@pytest.mark.parametrize('width', [480, 414, 390, 375, 360, 320, 280])
def test_narrow_viewports_keep_positive_column_width(width):
    params = design_ir.grid_params(width)
    assert params['columnWidth'] > 0, params
    assert params['columns'] == 4
    assert params['padding'] >= 16
    assert params['gutter'] >= 12


def test_mobile_ir_no_longer_serializes_negative_column_width():
    """The reported bug: ref_width=390 produced columnWidth=-10.17."""
    d = design(mobile=True, page_width=390, page_height=844)
    ir = design_ir.build_ir('Mobile', d, sr.resolve(d['stack']))
    assert ir['platform'] == 'mobile'
    assert ir['canvas']['refWidth'] == 390
    assert ir['canvas']['columnWidth'] > 0
    assert ir['canvas']['columns'] == 4


def test_mobile_item_grid_tracks_are_in_range():
    d = design(mobile=True, page_width=390, page_height=844,
               nodes={'sx': 0.0, 'sy': 0.0, 'sw': 1.0, 'sh': 0.1})
    ir = design_ir.build_ir('Mobile', d, sr.resolve(d['stack']))
    column = ir['items'][0]['box']['column']
    assert column['start'] >= 1
    assert column['start'] + column['span'] - 1 <= ir['canvas']['columns']


def test_build_ir_uses_resolve_stack_contract():
    d = design()
    ir = design_ir.build_ir('Demo', d)
    assert ir['stack']['plan']['family'] == 'html'
    assert ir['stack']['plan']['scriptExtension'] == '.js'


def test_manifest_from_ir_is_json_serializable():
    import json
    d = design()
    ir = design_ir.build_ir('Demo', d)
    manifest = design_ir.manifest_from_ir(
        ir, ir['stack']['plan']['family'], ir['stack']['selected'])
    text = json.dumps(manifest)
    assert 'Demo' in text
