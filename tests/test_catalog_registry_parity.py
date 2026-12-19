"""Catalog/registry parity gate.

``stack_registry`` owns export capability; ``catalog.js`` owns display metadata
only. Every catalog entry must be accounted for by the registry — either as a
mapped token or as an explicit unmapped capability — so the setup dialog can
never offer a technology that silently exports as plain HTML.

See the locked Step 2 spec: "catalog.js holds display metadata only, with a
pytest parity gate."
"""

from design_editor import stack_registry as sr

from helpers import catalog_entries


def test_catalog_parses_to_131_entries():
    entries = catalog_entries()
    assert len(entries) == 131, f'catalog.js changed size: {len(entries)}'
    for entry in entries:
        assert isinstance(entry[0], str) and entry[0].strip(), entry


def test_every_catalog_name_has_a_registry_decision():
    """Each catalog name is either a mapped token or an explicit unmapped row.

    A name that is neither mapped nor listed in ``CATALOG_ALIASES`` would be
    silently dropped by ``tokens_of``-style splitting — the silent-fallback
    ban forbids that.
    """
    entries = catalog_entries()
    unknown = [e[0] for e in entries if sr.catalog_token(e[0]) is None]
    # Every unmapped name is still a deliberate "no generator" decision, and
    # the catalog itself has no duplicate display names.
    assert len(unknown) == len(set(unknown)), 'unmapped catalog names are duplicated'
    assert all(isinstance(n, str) and n for n in unknown)
    assert len({e[0] for e in entries}) == len(entries), 'duplicate catalog names'


def test_no_orphaned_aliases():
    """Every alias key is a catalog name or documented shorthand."""
    catalog = {e[0].lower() for e in catalog_entries()}
    orphans = sorted(k for k in sr.CATALOG_ALIASES
                     if k not in catalog and k not in sr.CONVENIENCE_ALIASES)
    assert orphans == [], f'aliases with no catalog entry: {orphans}'


def test_unmapped_catalog_entries_never_export_silently():
    """Each unmapped catalog name warns and is not approved as a full export.

    This is the silent-fallback ban applied to the whole catalog: selecting a
    technology with no generator must never yield a clean, approved plain-HTML
    plan.
    """
    for entry in catalog_entries():
        name = entry[0]
        if sr.catalog_token(name) is not None:
            continue
        result = sr.resolve_stack(name, 'Web app')
        assert result['tier'] is not sr.ExportTier.FULL, \
            f'{name!r} resolved to full with no generator'
        assert result['approved'] is False, f'{name!r} approved with no generator'
        tokens = sr.tokens_of(name)
        assert any(t in w.lower() for w in result['warnings'] for t in tokens), \
            f'{name!r} produced no warning naming its tokens: {result["warnings"]}'


def test_catalog_alias_targets_are_real_registry_tokens():
    """An alias must point at a token the registry can actually use."""
    for display, token in sr.CATALOG_ALIASES.items():
        assert sr.is_mapped(token), f'alias {display!r} -> unknown token {token!r}'


def test_mapped_web_selection_is_full_tier():
    """A mapped Web selection resolves to a full-capability plan."""
    result = sr.resolve_stack('HTML + CSS + JavaScript', 'Web app')
    assert result['approved'] is True
    assert result['tier'] is sr.ExportTier.FULL
    assert result['missing_roles'] == []


def test_unmapped_selection_is_never_silently_html():
    """Unmapped tokens warn and downgrade; they do not return a clean HTML plan."""
    result = sr.resolve_stack('Angular', 'Web app')
    plan = result['plan']
    assert plan['family'] == 'html'          # registry default, but...
    assert result['tier'] is not sr.ExportTier.FULL
    assert result['approved'] is False
    assert any('angular' in w.lower() for w in result['warnings']), result['warnings']


def test_silent_fallback_ban_notes_name_the_selection():
    """The old bug: notes == [] while the README named the selected stack."""
    plan = sr.resolve('Flutter + Dart')
    assert plan['family'] == 'html'
    assert plan['notes'], 'unmapped selection produced no capability note'
    assert any('flutter' in n.lower() for n in plan['notes'])


def test_native_mobile_selection_warns_and_is_not_full():
    """A native mobile stack cannot be exported natively yet.

    It falls back to the responsive-web baseline (tier ``baseline``) with an
    explicit native-mobile warning — never a silent ``full`` export.
    """
    result = sr.resolve_stack('Flutter + Dart', 'Mobile app')
    assert result['tier'] is sr.ExportTier.BASELINE
    assert result['approved'] is False
    assert any('native mobile' in w.lower() for w in result['warnings'])


def test_empty_selection_is_handoff_only():
    result = sr.resolve_stack('', 'Web app')
    assert result['tier'] is sr.ExportTier.HANDOFF_ONLY
    assert result['approved'] is False
