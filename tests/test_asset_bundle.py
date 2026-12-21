"""Characterization tests for design_editor.asset_bundle (Step 11)."""
from pathlib import Path

from design_editor.asset_bundle import (
    asset_id,
    local_path,
    merge_assets,
    resolve_asset_file,
    svg_document,
    unique_asset_path,
)


def test_local_path_forms():
    assert local_path('icons/a.svg') == Path('icons/a.svg')
    original = Path('/x/y.svg')
    assert local_path(original) is original
    assert local_path('file:///tmp/a.svg') == Path('/tmp/a.svg')
    assert local_path('file:///tmp/my%20icon.svg') == Path('/tmp/my icon.svg')
    assert str(local_path('file://server/share/x')) == '//server/share/x'


def test_resolve_asset_file_joins_relative_and_keeps_absolute():
    assert resolve_asset_file('a.svg', '/proj') == Path('/proj/a.svg')
    assert resolve_asset_file('/abs/a.svg', '/proj') == Path('/abs/a.svg')


def test_asset_id_fallbacks():
    assert asset_id({'id': 'x', 'name': 'n'}) == 'x'
    assert asset_id({'name': 'n'}) == 'n'
    assert asset_id({}) == ''
    assert asset_id('not-a-dict') == ''


def test_merge_top_metadata_wins_scene_fills_and_order():
    node = {'assetName': 'A', 'assetSvg': '<svg>scene</svg>'}
    top = [{'id': 'a', 'name': 'A', 'svg': '<svg>top</svg>', 'label': 'L'}]
    merged = merge_assets(top, [{'nodes': [node]}])
    assert len(merged) == 1
    entry, scene = merged[0]
    assert entry['svg'] == '<svg>top</svg>'   # top metadata wins over scene
    assert entry['label'] == 'L'
    assert scene is node
    # scene assetSvg fills a missing svg
    filled = merge_assets([{'id': 'b', 'name': 'B'}],
                          [{'nodes': [{'assetName': 'B', 'assetSvg': '<svg>s</svg>'}]}])
    assert filled[0][0]['svg'] == '<svg>s</svg>'
    # ordering: scene order first, then top-only entries
    ordered = merge_assets([{'id': 'x', 'name': 'X'}, {'id': 'y', 'name': 'Y'}],
                           [{'nodes': [{'assetName': 'Y'},
                                       {'assetName': 'Z', 'assetProvider': 'm'}]}])
    assert [e['id'] for e, _ in ordered] == ['y', 'm:Z', 'x']


def test_merge_alias_matching():
    top = [{'id': 'home1', 'name': 'home', 'provider': 'material'},
           {'id': 'star1', 'name': 'star'}]
    pages = [{'nodes': [{'assetName': 'home', 'assetProvider': 'material'},
                        {'assetName': 'star'}]}]
    merged = merge_assets(top, pages)
    # qualified provider:name alias and bare-name alias both resolve to top entries
    assert [e['id'] for e, _ in merged] == ['home1', 'star1']


def test_merge_duplicate_ids_dedup():
    top = [{'id': 'd', 'name': 'first'}, {'id': 'd', 'label': 'second'}]
    pages = [{'nodes': [{'assetName': 'first'}, {'assetName': 'first'}]}]
    merged = merge_assets(top, pages)
    assert len(merged) == 1
    entry = merged[0][0]
    assert entry['name'] == 'first'
    assert entry['label'] == 'second'   # duplicate id merges into one entry


def test_svg_document_standalone_is_byte_identical():
    with_prolog = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                   '<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9">'
                   '<rect width="9" height="9"/></svg>')
    assert svg_document(with_prolog) == with_prolog
    bare = '<svg xmlns="http://www.w3.org/2000/svg"><circle cx="4" cy="4" r="4"/></svg>'
    assert svg_document(bare) == bare


def test_svg_document_fragment_wraps_with_tint():
    out = svg_document('<path d="M0 0h24v24H0z"/>')
    assert 'viewBox="0 0 24 24"' in out
    assert 'color="#334155"' in out                  # default tint
    tinted = svg_document('<path d="M0 0h24v24H0z"/>', {'tint': '#FF0000'})
    assert 'color="#FF0000"' in tinted               # node tint honored
    assert svg_document('<script>x</script>') == ''   # invalid fragment
    assert svg_document('') == ''


def test_unique_asset_path_allocations():
    used = set()
    assert unique_asset_path('icon.svg', used) == 'assets/icon.svg'
    assert 'assets/icon.svg' in used
    assert unique_asset_path('icon.svg', used) == 'assets/icon-2.svg'
    # case-insensitive collision (fresh set: 'ICON.SVG' lands on the -2 slot)
    assert unique_asset_path('ICON.SVG', {'assets/icon.svg'}) == 'assets/ICON-2.SVG'
    # the same used set keeps bumping: 'ICON-2.SVG' casefolds onto 'icon-2.svg'
    assert unique_asset_path('ICON.SVG', used) == 'assets/ICON-3.SVG'
    # '' / '..' fall back to the asset basename
    assert unique_asset_path('', set()) == 'assets/asset'
    assert unique_asset_path('..', set()) == 'assets/asset'
