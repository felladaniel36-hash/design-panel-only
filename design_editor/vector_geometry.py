"""Interpret the editor's canonical local-coordinate vector schema."""
import json
import math


def read_vector(obj):
    if obj.get('vector'):
        return json.loads(obj['vector'])
    nodes = []
    for x, y, dx, dy in json.loads(obj.get('points', '[]')):
        nodes.append(dict(x=x, y=y,
                          incoming=dict(x=x-dx, y=y-dy) if dx or dy else None,
                          outgoing=dict(x=x+dx, y=y+dy) if dx or dy else None,
                          type='symmetrical' if dx or dy else 'corner'))
    return dict(nodes=nodes, closed=bool(obj.get('closed')))


def is_polygon(vector):
    return (vector['closed'] and len(vector['nodes']) >= 3 and
            not any(n.get('incoming') or n.get('outgoing') for n in vector['nodes']))


def fmt(value):
    value = float(value) * 100
    if not math.isfinite(value):
        raise ValueError('Vector coordinates must be finite')
    return f'{value:.5f}'


def polygon_css(vector):
    return 'polygon(' + ','.join(f'{fmt(n["x"])}% {fmt(n["y"])}%' for n in vector['nodes']) + ')'


def svg_path(vector):
    nodes = vector['nodes']
    if not nodes:
        return ''
    def xy(p):
        return f'{fmt(p["x"])} {fmt(p["y"])}'
    commands = ['M' + xy(nodes[0])]
    for a, b in zip(nodes, nodes[1:] + (nodes[:1] if vector['closed'] else [])):
        if a.get('outgoing') or b.get('incoming'):
            commands.append('C' + ' '.join(map(xy, (a.get('outgoing') or a, b.get('incoming') or b, b))))
        else:
            commands.append('L' + xy(b))
    if vector['closed']:
        commands.append('Z')
    return ' '.join(commands)


def read_notches(notches):
    """Parsed per-edge notch fractions (R7), each clamped to [0, 0.99].

    Step 25 owner spec (no hard stop): the 0.99 ceiling supersedes Step 20's
    conservative 0.45 star-inset clamp so stored == rendered everywhere; 0.99
    keeps the notch just short of the center, so the polygon stays simple.
    """
    if not notches:
        return []
    try:
        raw = json.loads(notches)
    except (TypeError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    out = []
    for value in raw:
        try:
            fraction = float(value)
        except (TypeError, ValueError):
            out.append(0.0)
            continue
        out.append(min(0.99, max(0.0, fraction)) if math.isfinite(fraction) else 0.0)
    return out


def polygon_points(sides, notches=''):
    """Percent-space polygon points ``[(x, y), ...]`` (R7 side count + notches).

    Absent / empty / all-zero notches return the regular n-gon computed by
    the exact pre-notch expression ``50+50*sin(i*tau/n)`` so existing export
    output stays byte-identical. A positive notch t inserts an extra vertex
    at the edge midpoint pulled t of the way toward the center (50, 50);
    sides are clamped to [3, 24] as before.
    """
    count = max(3, min(24, int(float(sides))))
    points = [(50 + 50 * math.sin(i * math.tau / count),
               50 - 50 * math.cos(i * math.tau / count))
              for i in range(count)]
    fractions = read_notches(notches)
    if not any(t > 0 for t in fractions[:count]):
        return points
    out = []
    for edge in range(count):
        out.append(points[edge])
        t = fractions[edge] if edge < len(fractions) else 0.0
        if t > 0:
            nxt = points[(edge + 1) % count]
            mx = (points[edge][0] + nxt[0]) / 2
            my = (points[edge][1] + nxt[1]) / 2
            out.append((mx + (50 - mx) * t, my + (50 - my) * t))
    return out
