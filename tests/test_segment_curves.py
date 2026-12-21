"""Characterization tests for segment_curves: lerp, bisect, CurveOutline."""

import math

import pytest

from design_editor import segment_curves as sc

CUBIC = ((0, 0), (10, 0), (10, 10), (0, 10))   # a, b, c1, d


def test_lerp_interpolates_and_honours_endpoints():
    assert sc.lerp((0, 0), (10, 10), 0.5) == pytest.approx((5, 5))
    assert sc.lerp((0, 0), (10, 10), 0) == (0, 0)
    assert sc.lerp((0, 0), (10, 10), 1) == (10, 10)


def test_bisect_curve_t_zero_shares_start_point():
    left, right = sc.bisect_curve(CUBIC, 0)
    a, _, _, d = CUBIC
    assert left[0] == a
    assert left[3] == right[0] == a      # de Casteljau: sub-curves share p
    assert right[3] == d


def test_bisect_curve_t_one_shares_end_point():
    left, right = sc.bisect_curve(CUBIC, 1)
    a, _, _, d = CUBIC
    assert left[3] == right[0] == d      # p collapses onto d at t=1
    assert left[0] == a
    assert right[3] == d


def test_bisect_curve_midpoint_contract():
    left, right = sc.bisect_curve(CUBIC, 0.5)
    a, _, _, d = CUBIC
    assert left[0] == a
    assert right[-1] == d
    assert left[3] == right[0]
    assert left[3] == pytest.approx((7.5, 5))


def test_outline_line_path_length_and_endpoints():
    outline = sc.CurveOutline([['M', 0, 0], ['L', 10, 0], ['L', 10, 10]],
                              closed=False)
    assert outline.length == pytest.approx(20, abs=1e-6)
    # Observed: `ends` holds cumulative run distances, not endpoint tuples
    # (source: ends=[run[0][-1] for run in self.runs]).
    assert outline.ends == pytest.approx([10, 20])
    assert outline.points[-1] == (10, 10)


def test_outline_closed_square_includes_diagonal_close():
    outline = sc.CurveOutline(
        [['M', 0, 0], ['L', 10, 0], ['L', 10, 10], ['Z']], closed=True)
    assert outline.length == pytest.approx(20 + math.hypot(10, 10), abs=0.1)


def test_outline_empty_and_move_only_commands_are_zero_length():
    assert sc.CurveOutline([], closed=False).length == 0
    assert sc.CurveOutline([['M', 0, 0]], closed=True).length == 0


def test_section_guards_return_empty():
    outline = sc.CurveOutline([['M', 0, 0], ['L', 10, 0], ['L', 10, 10]],
                              closed=False)
    assert outline.section(25, 30) == []        # a beyond the outline length
    assert outline.section(5, 5 + 1e-9) == []   # zero-width interval


def test_path_pins_both_cut_endpoints():
    outline = sc.CurveOutline([['M', 0, 0], ['L', 10, 0], ['L', 10, 10]],
                              closed=False)
    start, end = (5, 0), (10, 5)
    result = outline.path([(0, outline.length)], start, end)
    assert result[0] == ['M', *start]
    assert result[-1][1:] == list(end)
