"""Deterministic section ids and content hashes.

Every exported element gets a stable ``id`` and a ``contentHash`` derived from
what the element *is* — canonicalized geometry, role, text, style and its
children — and nothing else. Selection state, locks, uids, labels, serials,
event/behaviour/handoff wiring and responsive overrides are deliberately
excluded, so:

- renaming a layer, reselecting it or rewiring an interaction does not change
  its hash;
- editing one sibling leaves every other sibling's hash untouched;
- the same content exported twice produces the same ids (byte-identical output).

Hashes are content-addressed, so a hash change means the element's rendered
identity changed — that is exactly what a developer or an agent needs when
diffing two exports.

Only the standard library is used.
"""
import hashlib
import json
import re

# Fields that define an element's rendered identity. Order is irrelevant: the
# canonical payload is serialized with sorted keys.
_GEOMETRY_KEYS = ('sx', 'sy', 'sw', 'sh')
_STYLE_KEYS = ('fill', 'secondary', 'tint', 'outline', 'fontSize', 'weight',
               'leading', 'alignment', 'family', 'corner', 'stroke', 'curve',
               'sides', 'angle', 'direction', 'shadow', 'textTracking',
               'textStroke', 'textCurve', 'italic')
_TEXT_KEYS = ('caption', 'text')

_HASH_RE = re.compile(r'[^a-z0-9]+')


def _number(value, digits=4):
    """Round a float for hashing; pass through anything non-numeric."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return round(float(value), digits)
    return value


def _clean(value):
    """Normalize a string for hashing (case- and whitespace-insensitive)."""
    if not isinstance(value, str):
        return value
    return ' '.join(value.split()).casefold()


def canonical_node(node):
    """The content-relevant subset of a node, as a JSON-safe dict."""
    if not isinstance(node, dict):
        return {}
    out = {
        'kind': node.get('kind') or '',
        'role': node.get('uiType') or '',
        'semantic': node.get('semantic') or '',
        'box': [_number(node.get(k, 0)) for k in _GEOMETRY_KEYS],
    }
    for key in _TEXT_KEYS:
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            out[key] = _clean(value)
    style = {k: node.get(k) for k in _STYLE_KEYS if node.get(k) not in (None, '')}
    if style:
        out['style'] = style
    if node.get('vector'):
        out['vector'] = _clean(node['vector'])
    if node.get('assetName'):
        out['assetName'] = _clean(node['assetName'])
    return out


def content_hash(node, children=()):
    """SHA-256 of the canonical payload, truncated to a readable 16 chars."""
    payload = dict(canonical_node(node))
    payload['children'] = list(children)
    blob = json.dumps(payload, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


def section_id(hash_):
    """Stable element id from a content hash."""
    return 'sec-' + (hash_ or '')[:12]


def _sort_key(node):
    return (_number(node.get('sy', 0)), _number(node.get('sx', 0)),
            str(node.get('uid') or ''))


def hash_tree(nodes):
    """Compute ``{uid: {'id', 'hash', 'children': [child ids]}}`` for a page.

    ``nodes`` is a flat list; parentage is read from ``parentUid``. Children are
    ordered by canvas position so the hash is independent of list order.
    """
    records = {}
    children_of = {}
    for node in nodes:
        if not isinstance(node, dict):
            continue
        uid = node.get('uid')
        if not uid:
            continue
        records[uid] = node
        parent = node.get('parentUid')
        if parent:
            children_of.setdefault(parent, []).append(uid)

    def compute(uid, seen):
        if uid in seen:
            return 'circular'
        seen = seen | {uid}
        node = records.get(uid)
        if node is None:
            return ''
        kids = sorted(children_of.get(uid, []),
                      key=lambda c: _sort_key(records.get(c, {})))
        child_hashes = [compute(kid, seen) for kid in kids]
        return content_hash(node, child_hashes)

    out = {}
    for uid in records:
        hash_ = compute(uid, frozenset())
        out[uid] = {'id': section_id(hash_), 'hash': hash_,
                    'children': [out[kid]['id'] for kid in
                                 sorted(children_of.get(uid, []),
                                        key=lambda c: _sort_key(records.get(c, {})))
                                 if kid in out]}
    return out


def attach_hashes(items):
    """Return a copy of ``items`` with ``id``/``contentHash`` added in place.

    The input list is not mutated; each returned node is a shallow copy.
    """
    nodes = [n for n in items if isinstance(n, dict)]
    hashes = hash_tree(nodes)
    out = []
    for node in nodes:
        copy = dict(node)
        record = hashes.get(node.get('uid'), {})
        copy['id'] = record.get('id', '')
        copy['contentHash'] = record.get('hash', '')
        out.append(copy)
    return out


def slug_for(value, fallback='section'):
    """A readable slug for an element id, used when a hash is unavailable."""
    slug = _HASH_RE.sub('-', str(value or '').casefold()).strip('-')
    return slug or fallback
