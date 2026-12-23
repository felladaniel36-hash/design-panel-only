"""Default node field values, mirroring the tools.js defaults object.

The QML canvas guarantees these via Tools.copy(); project files written by
older versions (or by hand) do not. The exporters and the live preview apply
with_defaults() so a minimal node renders identically to a canvas node
instead of raising a KeyError.

Keep this table in sync with tools.js: tests/test_node_defaults.py compares
the two.
"""
from __future__ import annotations

from typing import Any

DEFAULTS: dict[str, Any] = {    "templateNode": False,
    "templateUid": '',
    "companionUid": '',
    "caption": '',
    "padding": 0,
    "tint": '#111111',
    "iconInset": 0,
    "iconSide": '',
    "textStroke": 0,
    "textCurve": 0,
    "textTracking": 0,
    "autoText": False,
    "paragraphText": False,
    "italic": False,
    "ellipseMode": 'Ellipse',
    "arcStart": 0,
    "arcSweep": 90,
    "canvasHidden": False,
    "uiType": '',
    "uiLabel": '',
    "uiFill": '',
    "assetSvg": '',
    "assetName": '',
    "assetProvider": '',
    "fontSource": '',
    "event": {},
    "behaviour": {},
    "handoff": {},
    "eventJson": '{}',
    "behaviourJson": '{}',
    "handoffJson": '{}',
    "motionPreset": '',
    "clipL": 0,
    "clipT": 0,
    "clipR": 0,
    "clipB": 0,
    "cropMode": "In",
    "vector": '',
    "points": '[]',
    "closed": False,
    "uid": '',
    "parentUid": '',
    "groupUid": '',
    "label": '',
    "locked": False,
    "hidden": False,
    "flow": 'Column',
    "mobileFlow": 'Inherit',
    "mobileGap": 0,
    "mobileHidden": False,
    "gap": 8,
    "columns": 3,
    "semantic": 'Auto',
    "angle": 0,
    "skew": 0,
    "skewY": 0,
    "flipX": False,
    "flipY": False,
    "corner": 0,
    "sides": 5,
    "curve": 50,
    "fill": 'Solid',
    "secondary": '#20b7a0',
    "direction": 90,
    "stroke": 1,
    "outline": '#000000',
    "shadow": 0,
    "crop": 0,
    "fontSize": 16,
    "weight": 400,
    "leading": 120,
    "alignment": 'Left',
    "family": 'sans-serif',
    "motionX": 0,
    "motionY": 0,
    "motionAngle": 0,
    "motionScale": 100,
    "motionOpacity": 100,
    "duration": 0,}


def with_defaults(node: dict) -> dict:
    """A copy of node with every missing default filled in.

    Existing values win, including explicit False / 0 / "".
    """
    out = dict(DEFAULTS)
    for key, value in node.items():
        out[key] = value
    return out
