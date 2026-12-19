"""Starting window geometry that fits the visible desktop.

Qt reports ``QScreen.availableGeometry()`` in device-independent pixels, the
same units as the window size. On a 1920x1080 display at 150% scaling the
usable area is about 1280x680, so a fixed 1280x800 window would extend past
the bottom edge and its title bar (and close button) could be out of reach.

The window is centered on the work area and shrunk to fit it. The minimum
size from ``Panel.qml`` (920x320) is kept even when the work area is smaller.
Only plain numbers are used here, so the rule can be tested without Qt.
"""

MIN_WIDTH = 920
MIN_HEIGHT = 320


def fit_geometry(area, width, height, min_width=MIN_WIDTH, min_height=MIN_HEIGHT):
    """Return ``[x, y, width, height]`` for a window inside ``area``.

    ``area`` is ``(x, y, width, height)`` of the available desktop. The window
    is centered, then clamped so its top-left corner stays inside the area.
    If the window is larger than the area, its top-left corner is aligned to
    the area's top-left, so the title bar stays visible.
    """
    ax, ay, aw, ah = area
    w = max(min_width, min(width, aw))
    h = max(min_height, min(height, ah))
    x = ax + (aw - w) // 2
    y = ay + (ah - h) // 2
    x = max(ax, min(x, ax + aw - w))
    y = max(ay, min(y, ay + ah - h))
    return [x, y, w, h]


def geometry_for_screen(screen, width, height):
    """Fit a window to a screen, or return ``[]`` when there is no screen.

    ``screen`` only needs an ``availableGeometry()`` method that returns an
    object with ``x()``, ``y()``, ``width()`` and ``height()``, as ``QScreen``
    does.
    """
    if screen is None:
        return []
    area = screen.availableGeometry()
    return fit_geometry((area.x(), area.y(), area.width(), area.height()),
                        width, height)
