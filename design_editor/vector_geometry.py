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
