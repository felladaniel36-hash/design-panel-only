"""Node metadata twins: canonical dict + JSON-string transport, reconciled."""

import json

import pytest

from design_editor import twins


def test_dict_twin_wins_when_string_is_empty():
    node = {'uid': 'n1', 'event': {'onClick': {'action': 'navigate'}},
            'eventJson': ''}
    assert twins.reconcile_twin(node['event'], node['eventJson'], 'event') == \
        {'onClick': {'action': 'navigate'}}


def test_string_twin_is_decoded_when_dict_missing():
    node = {'uid': 'n1', 'eventJson': json.dumps({'onClick': {'action': 'go'}})}
    assert twins.reconcile_twin(node.get('event'), node['eventJson'], 'event') == \
        {'onClick': {'action': 'go'}}


def test_corrupt_twin_raises():
    with pytest.raises(twins.TwinDecodeError):
        twins.reconcile_twin(None, '{not json', 'event')


def test_canonical_node_twins_strips_transport_keys():
    node = {'uid': 'n1', 'event': {'a': 1}, 'eventJson': '{"a": 1}',
            'behaviour': {}, 'behaviourJson': '', 'handoff': {}, 'handoffJson': ''}
    out = twins.canonical_node_twins(node)
    assert 'eventJson' not in out and 'behaviourJson' not in out
    assert 'handoffJson' not in out
    assert out['event'] == {'a': 1}


def test_node_twins_reconciles_all_three():
    node = {'uid': 'n1', 'event': {'a': 1}, 'behaviourJson': '{"b":2}',
            'handoff': {'c': 3}}
    values = twins.node_twins(node)
    assert values['event'] == {'a': 1}
    assert values['behaviour'] == {'b': 2}
    assert values['handoff'] == {'c': 3}


def test_twins_round_trip_is_stable():
    node = {'uid': 'n1', 'event': {'a': 1}, 'behaviour': {'b': 2},
            'handoff': {'c': 3}}
    once = twins.canonical_node_twins(node)
    twice = twins.canonical_node_twins(once)
    assert once == twice
