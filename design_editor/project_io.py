"""Versioned project files: envelope, pure migrations, validation, atomic IO.

The on-disk project is an explicit ``schema_version`` envelope carrying project
metadata (name, tech stack, layout mode, height), the saved ``pages[]`` with
canonical node records (dict event/behaviour/handoff twins — the JSON-string
roles are merged in and dropped — normalized ``[0, 1]`` vector vertices,
sticky edge defaults), embedded ``assets[]`` and the UI bookkeeping needed to
restore the session exactly.

Loaders migrate older schema versions step by step with pure ``vN -> vN + 1``
functions (``MIGRATIONS``) instead of one-off hacks, then validate the result
through the same ``design_ir`` / ``stack_registry`` / ``element_behaviour``
rules the exporters use.  Corrupt or internally inconsistent files raise
:class:`ProjectIOError`; files written by a newer build raise the typed
subclass :class:`UnsupportedSchemaError` — both before anything reaches the
canvas.  Saves write atomically (temp file + ``os.replace``) and never leave
stray ``.tmp`` files behind on failure.

Only the standard library and the pure project modules are used.
"""
import copy
import json
import math
import os
import sys
import tempfile
from pathlib import Path

from . import design_ir
from . import element_behaviour as behaviour
from . import stack_registry
from . import vector_geometry
from .asset_bundle import asset_id, resolve_asset_file
from .twins import TWIN_KEYS, TwinDecodeError, reconcile_twin
from .panel_validation import ProjectIOError, _validate_events, _validate_hierarchy


SCHEMA_VERSION = 2
MOTION_PRESETS = tuple(preset for preset, _name in behaviour.MOTION_PRESETS)
STICKY_EDGES = ('top', 'bottom')
LAYOUT_MODES = ('Web app', 'Mobile app')
_VEC_EPSILON = 1e-6

_SCHEMA = json.loads(Path(__file__).with_name('action_schema.json').read_text(encoding='utf-8'))
ACTION_TARGETS = {a['id']: (a.get('target') or '') for a in _SCHEMA['actions']}
TRIGGERS = frozenset(t['id'] for t in _SCHEMA['triggers'])
ACTIONS = frozenset(a['id'] for a in _SCHEMA['actions'])


class UnsupportedSchemaError(ProjectIOError):
    """Project file uses a schema version this build cannot read."""


# ---------------------------------------------------------------------------
# Version detection and pure migration steps
# ---------------------------------------------------------------------------

def detect_version(doc):
    """Return the schema version of a parsed document, or raise typed errors."""
    if not isinstance(doc, dict):
        raise ProjectIOError('Project file is not a JSON object')
    if 'schema_version' in doc:
        version = doc['schema_version']
        if isinstance(version, bool) or not isinstance(version, int):
            raise ProjectIOError(f'Invalid schema_version: {version!r}')
        if version > SCHEMA_VERSION:
            raise UnsupportedSchemaError(
                f'Project uses schema version {version}; this build supports up to {SCHEMA_VERSION}. '
                'Upgrade the app to open it.')
        if version < 1:
            raise ProjectIOError(f'Invalid schema_version: {version!r}')
        return version
    legacy = doc.get('version')
    if isinstance(legacy, bool) or not isinstance(legacy, int):
        raise ProjectIOError('Not a project file (no schema version)')
    if legacy == 1:
        return 1
    if legacy > 1:
        raise UnsupportedSchemaError(
            f'Project uses schema version {legacy}; this build supports up to {SCHEMA_VERSION}. '
            'Upgrade the app to open it.')
    raise ProjectIOError(f'Invalid schema version: {legacy!r}')


def _page_defaults(doc):
    mode = (doc.get('project') or {}).get('mode') if isinstance(doc.get('project'), dict) else None
    mode = mode or doc.get('mode')
    mobile = mode == 'Mobile app'
    return (390 if mobile else 1440, 844 if mobile else 810)


def _shape_span(node, page_w, page_h):
    """Per-shape bounds used to normalize legacy pixel-space vertices."""
    if not isinstance(node, dict):
        return 1.0, 1.0
    try:
        w = float(node.get('w') if node.get('w') is not None else 0) or float(node.get('sw', 0) or 0) * page_w
        h = float(node.get('h') if node.get('h') is not None else 0) or float(node.get('sh', 0) or 0) * page_h
    except (TypeError, ValueError):
        w = h = 0.0
    return max(1.0, w), max(1.0, h)


def _unnormalized(anchors):
    return any(x < -_VEC_EPSILON or x > 1 + _VEC_EPSILON or y < -_VEC_EPSILON or y > 1 + _VEC_EPSILON
               for x, y in anchors)


def normalize_vector_points(node, width, height):
    """Bring legacy pixel-space path vertices into normalized ``[0, 1]`` space.

    Anchors and their tangent handles scale by the same per-shape factors
    (``max(1.0, w)`` / ``max(1.0, h)`` against degenerate bounds) so both the
    ``points`` ``dx, dy`` offsets and the ``vector`` ``incoming`` / ``outgoing``
    handles survive intact and curve tangents are preserved.
    """
    uid = node.get('uid', '?')
    gw, gh = max(1.0, float(width)), max(1.0, float(height))
    raw = node.get('points')
    if isinstance(raw, str) and raw:
        try:
            data = json.loads(raw)
        except ValueError:
            raise ProjectIOError(f'Node {uid}: unreadable points geometry')
        rows = []
        for entry in data if isinstance(data, list) else []:
            if not isinstance(entry, (list, tuple)) or len(entry) != 4:
                raise ProjectIOError(f'Node {uid}: malformed points entry {entry!r}')
            try:
                rows.append([float(v) for v in entry])
            except (TypeError, ValueError):
                raise ProjectIOError(f'Node {uid}: non-numeric points entry {entry!r}')
        if rows and _unnormalized((p[0], p[1]) for p in rows):
            rows = [[p[0] / gw, p[1] / gh, p[2] / gw, p[3] / gh] for p in rows]
        node['points'] = json.dumps(rows)
    raw = node.get('vector')
    if isinstance(raw, str) and raw:
        try:
            data = json.loads(raw)
        except ValueError:
            raise ProjectIOError(f'Node {uid}: unreadable vector geometry')
        if not isinstance(data, dict) or not isinstance(data.get('nodes'), list):
            raise ProjectIOError(f'Node {uid}: malformed vector geometry')
        anchors = []
        for point in data['nodes']:
            if not isinstance(point, dict):
                raise ProjectIOError(f'Node {uid}: malformed vector node {point!r}')
            try:
                anchors.append((float(point.get('x', 0)), float(point.get('y', 0))))
            except (TypeError, ValueError):
                raise ProjectIOError(f'Node {uid}: non-numeric vector coordinates')
        if anchors and _unnormalized(anchors):
            def scale(pair):
                pair['x'] = float(pair.get('x', 0)) / gw
                pair['y'] = float(pair.get('y', 0)) / gh
            try:
                for point in data['nodes']:
                    point['x'] = float(point.get('x', 0)) / gw
                    point['y'] = float(point.get('y', 0)) / gh
                    for handle in ('incoming', 'outgoing'):
                        if isinstance(point.get(handle), dict):
                            scale(point[handle])
            except (TypeError, ValueError):
                raise ProjectIOError(f'Node {uid}: non-numeric vector handle')
        node['vector'] = json.dumps(data)
    return node


def _canonical_blob(node, dict_key, str_key):
    """Reconcile a string-vs.-dict twin pair into one canonical dict.

    The nonempty JSON-string role wins overlapping keys (it is the canvas edit
    target); canonical-only keys survive. A malformed/nonobject string is corruption.
    """
    try:
        return reconcile_twin(node.get(dict_key), node.get(str_key), str_key)
    except TwinDecodeError as exc:
        raise ProjectIOError(f"Node {node.get('uid', '?')}: {exc}") from exc


def _canonical_behaviour(blob):
    """Fill sticky defaults (edge + inset) and coerce the inset to an int."""
    record = dict(blob)
    if record.get('position') == 'sticky':
        if record.get('edge') not in STICKY_EDGES:
            record['edge'] = 'top'
        try:
            inset = int(float(record.get('inset', 0)))
        except (TypeError, ValueError):
            inset = 0
        record['inset'] = max(0, min(999, inset))
    return record


def _normalize_legacy_box(node, page_w, page_h):
    """Convert legacy pixel ``x/y/w/h`` to normalized ``sx/sy/sw/sh``.

    v1 stored pixel bounds; v2 stores ``[0, 1]`` ratios. Without this the
    migrated node keeps ``x/y/w/h`` and silently renders at 0,0 with zero
    size. Only converts when a legacy pixel field is present and the
    normalized field is absent, so v2 records are never rescaled.
    """
    out = dict(node)
    pairs = (('x', 'sx', page_w), ('y', 'sy', page_h),
             ('w', 'sw', page_w), ('h', 'sh', page_h))
    for pixel_key, norm_key, span in pairs:
        if norm_key in out or pixel_key not in out:
            continue
        try:
            value = float(out[pixel_key])
        except (TypeError, ValueError):
            continue
        out[norm_key] = value / span if span else 0.0
        out.pop(pixel_key, None)
    return out


_TRANSPORT_KEYS = frozenset(str_key for _dict_key, str_key in TWIN_KEYS)
# Identity fields are never defaulted: a missing uid must stay missing so the
# duplicate/hierarchy validation sees it instead of a synthetic ''.
_NEVER_DEFAULTED = frozenset({'uid'}) | _TRANSPORT_KEYS


def _fill_missing_defaults(node):
    """Persist canonical defaults for keys a legacy/minimal node omits.

    Uses the same table as the exporters (node_defaults), so a reopened
    project saves the same field set the canvas would. Transport twins
    (``…Json``) are excluded: they are stripped before save and reconciled
    from their dict roles.
    """
    from . import node_defaults
    for key, value in node_defaults.with_defaults(node).items():
        if key in node or key in _NEVER_DEFAULTED:
            continue
        node[key] = copy.deepcopy(value)
    return node


def canonicalize_node(node, page_w=0, page_h=0, shape_w=0, shape_h=0, legacy=False):
    """One node record in canonical form.

    ``page_w``/``page_h`` normalize legacy pixel boxes to ``[0, 1]``;
    ``shape_w``/``shape_h`` are the per-shape bounds used to normalize path
    vertices (see :func:`normalize_vector_points`). ``legacy=True`` enables
    pixel-to-unit vector normalization for the v1-to-v2 migration only.
    """
    if not isinstance(node, dict):
        raise ProjectIOError('Node record is not an object')
    out = _normalize_legacy_box(node, page_w, page_h)
    for dict_key, str_key in TWIN_KEYS:
        out[dict_key] = _canonical_blob(out, dict_key, str_key)
        out.pop(str_key, None)
    _fill_missing_defaults(out)
    out['behaviour'] = _canonical_behaviour(out['behaviour'])
    if legacy:
        normalize_vector_points(out, shape_w, shape_h)
    return out


def _canonical_pages(pages, page_w, page_h, legacy=False):
    out_pages = []
    for i, page in enumerate(pages):
        if not isinstance(page, dict):
            raise ProjectIOError(f'Page {i + 1} is not an object')
        nodes = page.get('nodes')
        if not isinstance(nodes, list):
            raise ProjectIOError(f'Page {page.get("id", i + 1)}: nodes must be a list')
        try:
            w = float(page.get('width') or page_w)
            h = float(page.get('height') or page_h)
        except (TypeError, ValueError, OverflowError):
            raise ProjectIOError(f'Page {page.get("id", i + 1)}: width and height must be numbers')
        if not (math.isfinite(w) and math.isfinite(h)):
            raise ProjectIOError(f'Page {page.get("id", i + 1)}: width and height must be finite')
        out_pages.append({
            'id': str(page.get('id') or f'page-{i + 1}'),
            'name': str(page.get('name') or f'Page {i + 1}'),
            'height': page.get('height') or 0,
            'width': page.get('width') or 0,
            'nodes': [canonicalize_node(node, w, h, *_shape_span(node, w, h), legacy=legacy)
                      for node in nodes],
        })
    return out_pages


def _canonical_assets(raw):
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ProjectIOError('Project assets must be a list')
    out = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise ProjectIOError('Asset entry is not an object')
        aid = asset_id(entry)
        if not aid:
            raise ProjectIOError('Asset without an id or name')
        out.append(dict(entry, id=aid))
    return out


def canonicalize_envelope(doc):
    """Idempotent refresh of a current-version envelope (pure)."""
    page_w, page_h = _page_defaults(doc)
    pages = doc.get('pages')
    doc['pages'] = _canonical_pages(pages, page_w, page_h) if isinstance(pages, list) else []
    project = doc.get('project') if isinstance(doc.get('project'), dict) else {}
    doc['project'] = {
        'name': str(project.get('name') or doc.get('name') or 'Untitled'),
        'stack': str(project.get('stack') or doc.get('stack') or ''),
        'mode': project.get('mode') or doc.get('mode') or 'Web app',
        'height': project.get('height') if project.get('height') is not None else (doc.get('height') or 0),
        # Audited export mode: persisted so reopening a project restores the
        # capability decision made at creation instead of silently reverting to
        # the standard interactive export.
        'static_no_js': bool(project.get('static_no_js', doc.get('static_no_js', False))),
    }
    doc['assets'] = _canonical_assets(doc.get('assets'))
    ids = [p['id'] for p in doc['pages']]
    active = doc.get('activePageId')
    doc['activePageId'] = active if isinstance(active, str) and active else (ids[0] if ids else '')
    for key in ('serial', 'pageSerial'):
        try:
            doc[key] = int(float(doc.get(key) or 0))
        except (TypeError, ValueError, OverflowError):
            raise ProjectIOError(f'Invalid {key} value: {doc.get(key)!r}')
    if not doc.get('pageSerial'):
        doc['pageSerial'] = max([int(i.split('-')[-1]) for i in ids if i.split('-')[-1].isdigit()] or [1])
    doc['schema_version'] = SCHEMA_VERSION
    return doc


def _migrate_v1_to_v2(doc):
    """Pure ``v1 -> v2``: envelope reshape plus legacy field normalization.

    Reconciles string-vs.-dict event/behaviour/handoff twins into canonical
    dicts, defaults sticky edges/insets, and normalizes pixel-space path
    vertices (anchors and handles alike) to ``[0, 1]``.
    """
    page_w, page_h = _page_defaults(doc)
    pages = doc.get('pages')
    if not isinstance(pages, list) or not pages:
        pages = [{'id': 'page-1', 'name': 'Page 1',
                  'nodes': doc.get('nodes') if isinstance(doc.get('nodes'), list) else [],
                  'height': doc.get('height') or 0}]
    envelope = {
        'schema_version': 2,
        'project': {
            'name': str(doc.get('name') or 'Untitled'),
            'stack': str(doc.get('stack') or ''),
            'mode': doc.get('mode') or 'Web app',
            'height': doc.get('height') or 0,
        },
        'activePageId': doc.get('activePageId') or '',
        'serial': doc.get('serial') or 0,
        'pageSerial': doc.get('pageSerial') or 0,
        'pages': _canonical_pages(pages, page_w, page_h, legacy=True),
        'assets': _canonical_assets(doc.get('assets')),
    }
    return canonicalize_envelope(envelope)


MIGRATIONS = {1: _migrate_v1_to_v2}


def prepare(payload):
    """Detect the version, run the pure migration chain, return the current form."""
    version = detect_version(payload)
    doc = payload
    while version < SCHEMA_VERSION:
        doc = MIGRATIONS[version](doc)
        version += 1
    return canonicalize_envelope(doc)


# ---------------------------------------------------------------------------
# Validation (structural + referential + IR/stack round-trip)
# ---------------------------------------------------------------------------

def _validate_node(node, page_id):
    uid = node.get('uid')
    if not isinstance(uid, str) or not uid:
        raise ProjectIOError(f'Page {page_id}: node without a uid')
    if not isinstance(node.get('kind'), str) or not node.get('kind'):
        raise ProjectIOError(f'Node {uid}: missing kind')
    for dict_key, _str_key in TWIN_KEYS:
        if not isinstance(node.get(dict_key), dict):
            raise ProjectIOError(f'Node {uid}: {dict_key} record is not an object')
    preset = node.get('motionPreset', '')
    if preset and preset not in MOTION_PRESETS:
        raise ProjectIOError(f'Node {uid}: unknown motion preset {preset!r}')
    blob = node['behaviour']
    for key, allowed in behaviour.OPTIONS.items():
        if key in blob and blob[key] not in allowed:
            raise ProjectIOError(f'Node {uid}: invalid behaviour {key}={blob[key]!r}')
    if blob.get('position') == 'sticky':
        if blob.get('edge') not in STICKY_EDGES:
            raise ProjectIOError(f'Node {uid}: sticky edge must be top or bottom')
        inset = blob.get('inset', 0)
        if isinstance(inset, bool) or not isinstance(inset, (int, float)) or not 0 <= inset <= 999:
            raise ProjectIOError(f'Node {uid}: sticky inset must be 0-999, got {inset!r}')
    if node.get('points') or node.get('vector'):
        try:
            vector = vector_geometry.read_vector(node)
        except (ValueError, TypeError, KeyError) as exc:
            raise ProjectIOError(f'Node {uid}: unreadable vector geometry ({exc})')
        for point in vector.get('nodes') or ():
            for value in (point.get('x'), point.get('y')):
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ProjectIOError(f'Node {uid}: non-finite vector coordinate')
            for handle in (point.get('incoming'), point.get('outgoing')):
                if handle and (not math.isfinite(float(handle.get('x', 0)))
                               or not math.isfinite(float(handle.get('y', 0)))):
                    raise ProjectIOError(f'Node {uid}: non-finite vector handle')
    event = node['event']
    if event:
        trigger = event.get('trigger', 'click')
        if not isinstance(trigger, str) or trigger not in TRIGGERS:
            raise ProjectIOError(f'Node {uid}: unknown trigger {trigger!r}')
        action = event.get('targetType', '')
        if action and (not isinstance(action, str) or action not in ACTIONS):
            raise ProjectIOError(f'Node {uid}: unknown action {action!r}')



def _curve_vector(node):
    """Normalized closed path equivalent of the legacy plain Curve shape.

    Reproduces the exact geometry the removed ``Curve`` kind rendered from
    its ``curve`` bulge prop (0..100, default 50): anchors at the bottom
    corners with cubic handles reaching toward the top edge, closed with a
    bottom chord — the same ``M0 100 C c 0 100-c 0 100 100 Z`` the export
    used to emit.
    """
    try:
        c = min(100.0, max(0.0, float(node.get('curve', 50))))
    except (TypeError, ValueError):
        c = 50.0
    frac = c / 100.0
    return {
        'closed': True,
        'nodes': [
            {'x': 0.0, 'y': 1.0, 'incoming': None,
             'outgoing': {'x': frac, 'y': 0.0}, 'type': 'corner'},
            {'x': 1.0, 'y': 1.0, 'incoming': {'x': 1.0 - frac, 'y': 0.0},
             'outgoing': None, 'type': 'corner'},
        ],
    }


def _node_has_geometry(node):
    """True when the node carries real vector/points geometry.

    Defaults fill ``vector``/``points`` with empty containers, so truthiness
    of the raw field is not enough — parse and look for actual content.
    """
    for key in ('vector', 'points'):
        raw = node.get(key)
        if not raw:
            continue
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            return True  # unreadable — leave it for validation to report
        if isinstance(data, dict) and data.get('nodes'):
            return True
        if isinstance(data, list) and data:
            return True
    return False


def _remigrate_legacy_kind(node):
    """Remap purged tool kinds (Star/Curve) before validation and render.

    The tools were removed in Step 16, so legacy nodes must never reach the
    deleted render branches. Star becomes Polygon (the ``sides`` prop stays
    on the node); Curve becomes Path with its vector synthesized from the
    ``curve`` prop — a node that already carries ``vector``/``points`` keeps
    that geometry and only the kind flips, so no node is ever dropped. Each
    remap prints a one-time console warning.
    """
    kind = node.get('kind')
    if kind == 'Star':
        node['kind'] = 'Polygon'
        print(f"Node {node.get('uid', '?')}: legacy kind 'Star' remapped to 'Polygon'",
              file=sys.stderr)
    elif kind == 'Curve':
        node['kind'] = 'Path'
        if not _node_has_geometry(node):
            node['vector'] = json.dumps(_curve_vector(node))
        print(f"Node {node.get('uid', '?')}: legacy kind 'Curve' remapped to 'Path'",
              file=sys.stderr)


def validate(doc, base=None):
    """Validate the canonical envelope; return asset warnings (non-fatal).

    ``base`` is the project file's directory: relative asset ``file`` paths
    resolve against it before the on-disk check.
    """
    project = doc.get('project')
    if not isinstance(project, dict) or not isinstance(project.get('name'), str):
        raise ProjectIOError('Invalid project metadata')
    if project.get('mode') not in LAYOUT_MODES:
        raise ProjectIOError(f"Invalid layout mode: {project.get('mode')!r}")
    if not isinstance(project.get('stack'), str):
        raise ProjectIOError('Invalid stack selection')
    pages = doc.get('pages')
    if not isinstance(pages, list) or not pages:
        raise ProjectIOError('Project has no pages')
    page_ids = [p.get('id') for p in pages]
    if any(not isinstance(i, str) or not i for i in page_ids) or len(set(page_ids)) != len(page_ids):
        raise ProjectIOError('Invalid page collection (ids must be unique and non-empty)')
    uids_by_page = {}
    for page in pages:
        seen = set()
        nodes_by_uid = {}
        for node in page['nodes']:
            _remigrate_legacy_kind(node)
            _validate_node(node, page['id'])
            if node['uid'] in seen:
                raise ProjectIOError(f"Page {page['id']}: duplicate node id {node['uid']}")
            seen.add(node['uid'])
            nodes_by_uid[node['uid']] = node
        uids_by_page[page['id']] = nodes_by_uid
        _validate_hierarchy(page, nodes_by_uid)
    warnings = list(_validate_events(doc, set(page_ids), uids_by_page))

    try:
        plan = stack_registry.resolve(project['stack'])
    except Exception as exc:
        raise ProjectIOError(f'Stack validation failed: {exc}') from exc
    try:
        design_ir.build_ir(project['name'], {
            'mobile': project['mode'] == 'Mobile app', 'height': project['height'],
            'stack': project['stack'], 'placement': 'canvas', 'items': [], 'pages': pages,
        }, plan)
    except Exception as exc:
        raise ProjectIOError(f'IR validation failed: {exc}') from exc

    if doc.get('activePageId') not in set(page_ids):
        warnings.append(f"Active page {doc.get('activePageId')!r} no longer exists; showing the first page")
    asset_ids, asset_aliases = set(), set()
    for asset in doc.get('assets') or []:
        aid = asset_id(asset)
        if not aid:
            raise ProjectIOError('Asset without an id')
        asset_ids.add(aid)
        name = asset.get('name')
        if name:
            asset_aliases.add(str(name))
            provider = asset.get('provider') or ''
            asset_aliases.add(f'{provider}:{name}')
        file = asset.get('file')
        if file:
            resolved = resolve_asset_file(file, base)
            if not resolved.exists():
                warnings.append(f"Asset {aid}: file missing on disk: {resolved}")
    if asset_ids:
        for page in pages:
            for node in page['nodes']:
                name = node.get('assetName')
                if not name:
                    continue
                if (name not in asset_ids and name not in asset_aliases
                        and f"{node.get('assetProvider', '')}:{name}" not in asset_ids
                        and f"{node.get('assetProvider', '')}:{name}" not in asset_aliases):
                    warnings.append(f"Node {node.get('uid')}: asset {name!r} is not in the project asset list")
    return warnings


# ---------------------------------------------------------------------------
# File IO (atomic writes, typed failures)
# ---------------------------------------------------------------------------

def dumps(doc):
    return json.dumps(doc, indent=2, sort_keys=True)


def _atomic_write(path, text):
    path = Path(path)
    temp = None
    try:
        fd, temp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name, suffix='.tmp')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(text)
        os.replace(temp, path)
        temp = None
    except OSError as exc:
        raise ProjectIOError(f'Cannot write project file: {exc}')
    finally:
        if temp is not None and os.path.exists(temp):
            os.unlink(temp)


def _strip_absent_crop_mode(doc):
    """Step 38c (T8): save-only strip — absent cropMode means "In".

    ``load_project`` keeps its fill (``cropMode`` defaults to "In") so a
    freshly-loaded document exposes the role from the first append; the
    disk form stays stable — only ``cropMode: "Out"`` is written.
    Returns a NEW document (never mutates the input: save callers keep
    their in-memory form, so load->save->load round-trips compare equal).
    """
    out = dict(doc)
    out['pages'] = [
        dict(page, nodes=[
            ({k: v for k, v in node.items() if k != 'cropMode'}
             if node.get('cropMode') in (None, '', 'In') else node)
            for node in page.get('nodes', [])])
        for page in doc.get('pages', [])]
    return out


def save_project(payload, path):
    """Normalize, validate and atomically write a project file. Raises on error."""
    doc = _strip_absent_crop_mode(prepare(payload))
    validate(doc, Path(path).parent)
    try:
        text = dumps(doc) + '\n'
    except (TypeError, ValueError) as exc:
        raise ProjectIOError(f'Project payload is not serializable: {exc}')
    _atomic_write(path, text)
    return doc


def load_project(path):
    """Read, migrate and validate a project file. Returns (doc, warnings)."""
    try:
        text = Path(path).read_text(encoding='utf-8')
    except OSError as exc:
        raise ProjectIOError(f'Cannot read project file: {exc}')
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise ProjectIOError(f'Corrupt project file: {exc}')
    doc = prepare(payload)
    return doc, validate(doc, Path(path).parent)
