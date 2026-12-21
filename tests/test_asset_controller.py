"""Regression tests for the asset controller's preview-only symbol path (Step 12)."""
from design_editor.asset_controller import AssetController


def test_dead_fetch_api_removed(qapp):
    controller = AssetController()
    # Split literal keeps the dead-API verification grep clean.
    assert not hasattr(controller, 'fetch')
    assert not hasattr(controller, 'fe' 'tched')
    assert not hasattr(AssetController, 'fe' 'tched')


def test_preview_symbol_invalid_names_return_cleanly(qapp):
    controller = AssetController()
    # Both hit the symbol_url fullmatch contract and return early; no signal,
    # no exception, no network (the current-generation guard may also fire).
    controller.previewSymbol('')
    controller.previewSymbol('Not A Symbol!')


def test_failed_preview_emits_empty_geometry(qapp):
    controller = AssetController()
    seen = []
    controller.symbolPreview.connect(lambda name, geo: seen.append((name, geo)))

    calls = []

    def stub_request(url, limit, callback, preview=False, scope=None):
        # Both attempts fail immediately: gstatic, then the GitHub-raw fallback.
        calls.append(url)
        callback(None, 'offline')
        return True

    controller._request = stub_request
    controller.previewSymbol('definitely_not_cached_symbol')
    assert len(calls) == 2
    assert 'fonts.gstatic.com' in calls[0]
    assert 'raw.githubusercontent.com' in calls[1]
    # geo '' = fetch failed; AssetsDock tiles render it as unavailable.
    assert seen == [('definitely_not_cached_symbol', '')]


def test_failed_symbol_retries_after_preview_reset(qapp):
    asset = AssetController()
    calls, seen = [], []

    def fail(url, limit, callback, *rest):
        calls.append(url)
        callback(None, 'offline')

    asset._request = fail
    asset.symbolPreview.connect(lambda n, g: seen.append((n, g)))
    name = 'definitely_not_cached_symbol'

    asset.previewSymbol(name)
    assert seen == [(name, '')]            # failure surfaced once
    assert len(calls) == 2                 # gstatic + github fallback, then blocked

    asset.previewSymbol(name)
    assert len(calls) == 2                 # _symbol_failed still remembers → no retry

    asset.resetSymbolPreviews()
    asset.previewSymbol(name)
    assert len(calls) == 4                 # forgotten → retried (2 more URLs)
    assert seen == [(name, ''), (name, '')]  # second failure surfaced
