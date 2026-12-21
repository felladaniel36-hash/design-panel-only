"""Server pairing in the resolve() plan (Step 2, Fix A)."""

from design_editor import stack_registry


def test_template_default_server_is_the_syntax_runtime():
    plan = stack_registry.resolve('EJS')
    assert plan['server'] == 'express'


def test_non_template_stack_has_no_server():
    plan = stack_registry.resolve('HTML + CSS + JavaScript')
    assert plan['server'] == ''


def test_mismatched_server_selection_is_surfaced_as_a_warning():
    result = stack_registry.resolve_stack('EJS + Fastify')
    assert any("Server 'fastify'" in w for w in result['warnings'])


def test_matching_server_selection_adds_no_server_warning():
    result = stack_registry.resolve_stack('Express + EJS')
    assert not any('ship a' in w for w in result['warnings'])
