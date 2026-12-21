"""Characterization tests for merge_paths: welding errors and happy paths."""

from design_editor import merge_paths as mp


def _part(commands, closed=False, stroke=1):
    return {'closed': closed, 'stroke': stroke, 'commands': commands}


def test_error_single_closed_or_thin_part():
    one = _part([['M', 0, 0], ['L', 10, 0]])
    expected = {'error': 'Select at least two open paths. Trim closed outlines first.'}
    assert mp.merge_paths([one]) == expected
    assert mp.merge_paths([one, _part([['M', 0, 0], ['L', 1, 1]], closed=True)]) == expected
    assert mp.merge_paths([one, _part([['M', 0, 0]])]) == expected


def test_error_manual_endpoint_pair_invalid():
    a = _part([['M', 0, 0], ['L', 10, 0]])
    b = _part([['M', 50, 50], ['L', 60, 50]])
    expected = {'error': 'Choose two different open endpoints.'}
    assert mp.merge_paths([a, b], manual=(0, 0)) == expected
    assert mp.merge_paths([a, b], manual=(-1, 3)) == expected


def test_error_manual_pair_within_one_simple_outline():
    a = _part([['M', 0, 0], ['L', 10, 0]])
    b = _part([['M', 50, 50], ['L', 60, 50]])
    assert mp.merge_paths([a, b], manual=(0, 1)) == {
        'error': 'This outline needs another node or a curve before it can close.'}


def test_error_paths_do_not_meet_end_to_end():
    a = _part([['M', 0, 0], ['L', 10, 0]])
    b = _part([['M', 50, 50], ['L', 60, 50]])
    assert mp.merge_paths([a, b]) == {
        'error': 'The selected paths do not meet end to end.'}


def test_error_near_tie_ambiguity_is_reported():
    # Stroke 1 -> tolerance max(.35, min(8, 1/1+... )) = 1.30; the two rival
    # starts sit 0.05 and 0.10 from p1's end, so the gap between hits (0.05)
    # is under the 0.15 ambiguity threshold.
    p1 = _part([['M', 0, 0], ['L', 10, 0]])
    p2 = _part([['M', 10.05, 0], ['L', 50, 50]])
    p3 = _part([['M', 10.1, 0], ['L', 100, 100]])
    assert mp.merge_paths([p1, p2, p3]) == {
        'error': 'Several endpoints meet at one spot. Merge an unbranched outline.'}


def test_chain_two_paths_welds_into_open_outline():
    a = _part([['M', 0, 0], ['L', 10, 0]])
    b = _part([['M', 10, 0], ['L', 20, 0]])
    result = mp.merge_paths([a, b])
    assert 'error' not in result
    assert result['closed'] is False
    assert result['commands'][0][0] == 'M'


def test_loop_two_paths_closes_the_outline():
    a = _part([['M', 0, 0], ['L', 10, 0]])
    b = _part([['M', 10, 0], ['L', 0, 0]])
    result = mp.merge_paths([a, b])
    assert 'error' not in result          # no error implies every part was seen
    assert result['closed'] is True


def test_manual_join_of_non_touching_paths_succeeds():
    a = _part([['M', 0, 0], ['L', 10, 0]])
    b = _part([['M', 50, 50], ['L', 60, 50]])
    result = mp.merge_paths([a, b], manual=(1, 2))
    assert 'error' not in result
    assert result['closed'] is False
    assert result['commands'][0][0] == 'M'
