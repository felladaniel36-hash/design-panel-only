"""Characterization tests for element_behaviour: settings, twins, attributes."""

import html
import json

from design_editor import element_behaviour as eb


def test_settings_keeps_only_non_default_option_values():
    obj = {'behaviour': {'state': 'error', 'position': 'fixed',
                         'overflow': 'default', 'width': 'hug'}}
    assert eb.settings(obj) == {'state': 'error', 'position': 'fixed',
                                'width': 'hug'}


def test_settings_keeps_true_feedback_only():
    assert eb.settings({'behaviour': {'feedback': True}}) == {'feedback': True}
    assert eb.settings({'behaviour': {'feedback': 'yes'}}) == {}


def test_settings_sticky_inset_clamped_into_range():
    assert eb.settings({'behaviour': {'position': 'sticky',
                                      'inset': 1500}})['inset'] == 999
    assert eb.settings({'behaviour': {'position': 'sticky',
                                      'inset': -5}})['inset'] == 0
    assert eb.settings({'behaviour': {'position': 'sticky',
                                      'inset': 'wide'}})['inset'] == 0


def test_settings_sticky_edge_is_bottom_only_when_exactly_bottom():
    assert eb.settings({'behaviour': {'position': 'sticky',
                                      'edge': 'bottom'}})['edge'] == 'bottom'
    assert eb.settings({'behaviour': {'position': 'sticky',
                                      'edge': 'left'}})['edge'] == 'top'
    assert eb.settings({'behaviour': {'position': 'sticky'}})['edge'] == 'top'


def test_settings_non_sticky_has_no_edge_or_inset():
    s = eb.settings({'behaviour': {'position': 'fixed', 'inset': 50,
                                   'edge': 'bottom'}})
    assert 'edge' not in s and 'inset' not in s


def test_behaviour_json_twin_wins_over_behaviour_dict():
    """ADR 0001: the JSON transport twin beats the canonical dict."""
    obj = {'behaviour': {'position': 'fixed'},
           'behaviourJson': json.dumps({'position': 'sticky', 'inset': 50})}
    s = eb.settings(obj)
    assert s['position'] == 'sticky'
    assert s['inset'] == 50


def test_attributes_include_data_behaviour_for_non_empty_settings():
    attrs = eb.attributes({'behaviour': {'position': 'fixed'}}, 1440, 810, False)
    start = attrs.index('data-behaviour="') + len('data-behaviour="')
    payload = attrs[start:attrs.index('"', start)]
    assert json.loads(html.unescape(payload)) == {'position': 'fixed'}


def test_attributes_omit_data_behaviour_for_empty_settings():
    assert eb.attributes({}, 1440, 810, False) == ''


def test_capture_adds_data_design_box_with_computed_dimensions():
    obj = {'sx': 0.5, 'sy': 0.25, 'sw': 0.5, 'sh': 0.5,
           'behaviour': {'position': 'fixed'}}
    attrs = eb.attributes(obj, 1440, 810, True)
    start = attrs.index('data-design-box="') + len('data-design-box="')
    box = attrs[start:attrs.index('"', start)]
    # sx*1440, sy*810, sw*1440, sh*810, each %.8f
    assert box == '720.00000000,202.50000000,720.00000000,405.00000000'
    assert len(box.split(',')) == 4


def test_capture_false_omits_data_design_box():
    obj = {'sx': 0.5, 'sy': 0.25, 'sw': 0.5, 'sh': 0.5}
    assert 'data-design-box' not in eb.attributes(obj, 1440, 810, False)
