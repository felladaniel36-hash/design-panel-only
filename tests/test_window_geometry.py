"""Starting window geometry must fit the visible desktop.

Synthetic work areas stand in for QScreen.availableGeometry(), so these checks
run without a display and give the same answer on every CI runner.
"""

import pytest

from design_editor.window_geometry import fit_geometry, geometry_for_screen


class _Rect:
    def __init__(self, x, y, w, h):
        self._r = (x, y, w, h)

    def x(self):
        return self._r[0]

    def y(self):
        return self._r[1]

    def width(self):
        return self._r[2]

    def height(self):
        return self._r[3]


class _FakeScreen:
    """Same method shape as QScreen: availableGeometry() -> rect-like."""

    def __init__(self, x, y, w, h):
        self._rect = _Rect(x, y, w, h)

    def availableGeometry(self):
        return self._rect


def test_1080p_at_150_percent_clamps_height_and_keeps_title_bar():
    # 1920x1080 at 150% is 1280x720 logical; a 40px taskbar leaves 1280x680.
    # The old fixed 1280x800 window overflowed the bottom edge.
    assert fit_geometry((0, 0, 1280, 680), 1280, 800) == [0, 0, 1280, 680]


def test_1080p_at_100_percent_centers_the_default_window():
    assert fit_geometry((0, 0, 1920, 1040), 1280, 800) == [320, 120, 1280, 800]


def test_second_monitor_at_negative_origin_is_centered_on_its_own_area():
    assert fit_geometry((-1920, -116, 1920, 1040), 1280, 800) == [-1600, 4, 1280, 800]


def test_work_area_offset_by_a_top_taskbar_is_respected():
    # Taskbar at the top: the work area starts 40px down.
    x, y, w, h = fit_geometry((0, 40, 1280, 680), 1280, 800)
    assert (x, w, h) == (0, 1280, 680)
    assert y == 40


def test_minimum_size_is_kept_when_the_area_is_smaller():
    # Below the 920x320 minimum from Panel.qml, the minimum wins.
    assert fit_geometry((0, 0, 800, 300), 1280, 800) == [0, 0, 920, 320]


@pytest.mark.parametrize('area', [
    (0, 0, 1280, 680),
    (0, 0, 1920, 1040),
    (-1920, -116, 1920, 1040),
    (0, 40, 1366, 728),
    (0, 0, 2560, 1400),
])
def test_top_left_corner_is_always_on_the_desktop(area):
    ax, ay, aw, ah = area
    x, y, w, h = fit_geometry(area, 1280, 800)
    assert ax <= x <= ax + aw - 1
    assert ay <= y <= ay + ah - 1
    if h <= ah:
        assert y + h <= ay + ah
    if w <= aw:
        assert x + w <= ax + aw


def test_geometry_for_screen_uses_available_geometry_of_the_screen():
    screen = _FakeScreen(0, 0, 1280, 680)
    assert geometry_for_screen(screen, 1280, 800) == [0, 0, 1280, 680]


def test_geometry_for_screen_without_a_screen_returns_empty_list():
    # Panel.qml then keeps its own default size and position.
    assert geometry_for_screen(None, 1280, 800) == []
