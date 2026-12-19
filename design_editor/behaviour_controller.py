"""Live mirror of the selected item's action & behaviour state for QML.

The controller owns the field set shared by ``design_ir.py`` and
``stack_export.py`` — spatial behaviour (normal/fixed/sticky with edge + inset),
component states, interaction trigger and targets, visibility and motion — and
validates every edit against the same option lists those exporters emit.
Selecting an item loads its record (``load``) and every change notifies QML
(``stateChanged``), so bound controls, canvas badges and the selection panel
update immediately.
"""
import json
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from .element_behaviour import MOTION_PRESETS, OPTIONS
from .twins import TwinDecodeError, reconcile_twin
from .prototype_actions import ITEM_SCOPED_ACTIONS

_SCHEMA = json.loads(Path(__file__).with_name('action_schema.json').read_text(encoding='utf-8'))
TRIGGERS = tuple(t['id'] for t in _SCHEMA['triggers'])
TRIGGER_NAMES = {t['id']: t['name'] for t in _SCHEMA['triggers']}
MOMENTARY_TRIGGERS = frozenset(t['id'] for t in _SCHEMA['triggers'] if t.get('momentary'))
ACTIONS = tuple(a['id'] for a in _SCHEMA['actions'])
ACTION_NAMES = {a['id']: f"{a['group']} \u203a {a['name']}" for a in _SCHEMA['actions']}
ACTION_TARGETS = {a['id']: (a.get('target') or '') for a in _SCHEMA['actions']}
MOMENTARY_ACTIONS = frozenset(a['id'] for a in _SCHEMA['actions'] if a.get('momentary'))
ALLOW_SELF_ACTIONS = frozenset(a['id'] for a in _SCHEMA['actions'] if a.get('allowSelf'))
VISIBILITY = (('visible', 'Visible'), ('canvas', 'Hide on canvas'), ('hidden', 'Hide everywhere'))
POSITIONS = (('parent', 'Scrolls with parent'), ('fixed', 'Fixed to viewport'), ('sticky', 'Sticky'))

_DEFAULTS = {
    'activeId': '', 'activeKind': '', 'activeLabel': '',
    'trigger': 'click', 'targetType': '', 'targetPageId': '', 'targetId': '',
    'position': 'parent', 'edge': 'top', 'inset': 0,
    'componentState': 'default', 'feedback': False,
    'visibility': 'visible', 'motionPreset': '', 'duration': 600,
}


def _blob(node, dict_key, str_key):
    """Read a canonical dict plus transport twin without silently masking errors."""
    try:
        return reconcile_twin(node.get(dict_key), node.get(str_key), str_key)
    except TwinDecodeError as exc:
        raise TwinDecodeError(f"Node {node.get('uid', '?')}: {exc}") from exc


def _outer_json(text, label, fallback):
    if not text:
        return fallback
    try:
        return json.loads(text)
    except (ValueError, TypeError) as exc:
        raise TwinDecodeError(f'Malformed {label}: {exc}') from exc


class BehaviourController(QObject):
    stateChanged = Signal()
    activeChanged = Signal()

    def __init__(self):
        super().__init__()
        self._data = dict(_DEFAULTS)
        self._summary = ''
        self._pages = []
        self._error = ''
        self._source_page_id = ''

    # ---- bound state (read-only properties; edits go through set()) ----
    activeId = Property(str, lambda self: self._data['activeId'], notify=stateChanged)
    activeKind = Property(str, lambda self: self._data['activeKind'], notify=stateChanged)
    activeLabel = Property(str, lambda self: self._data['activeLabel'], notify=stateChanged)
    trigger = Property(str, lambda self: self._data['trigger'], notify=stateChanged)
    targetType = Property(str, lambda self: self._data['targetType'], notify=stateChanged)
    targetPageId = Property(str, lambda self: self._data['targetPageId'], notify=stateChanged)
    targetId = Property(str, lambda self: self._data['targetId'], notify=stateChanged)
    position = Property(str, lambda self: self._data['position'], notify=stateChanged)
    edge = Property(str, lambda self: self._data['edge'], notify=stateChanged)
    inset = Property(int, lambda self: self._data['inset'], notify=stateChanged)
    componentState = Property(str, lambda self: self._data['componentState'], notify=stateChanged)
    feedback = Property(bool, lambda self: self._data['feedback'], notify=stateChanged)
    visibility = Property(str, lambda self: self._data['visibility'], notify=stateChanged)
    motionPreset = Property(str, lambda self: self._data['motionPreset'], notify=stateChanged)
    duration = Property(int, lambda self: self._data['duration'], notify=stateChanged)
    summary = Property(str, lambda self: self._summary, notify=stateChanged)
    error = Property(str, lambda self: self._error, notify=stateChanged)

    # ---- load / edit ---------------------------------------------------
    @Slot(str, str)
    def load(self, node_json, pages_json=''):
        """Mirror the selected node's saved record into the bound state."""
        try:
            node = _outer_json(node_json, 'node', {})
            if not isinstance(node, dict):
                raise TwinDecodeError('Node must be a JSON object')
            if pages_json:
                pages = _outer_json(pages_json, 'pages', [])
                if not isinstance(pages, list) or any(not isinstance(p, dict) for p in pages):
                    raise TwinDecodeError('Pages must be a JSON array of objects')
                self._pages = pages
            event = _blob(node, 'event', 'eventJson')
            behaviour = _blob(node, 'behaviour', 'behaviourJson')
            _blob(node, 'handoff', 'handoffJson')
        except TwinDecodeError as exc:
            self._fail(str(exc))
            return
        self._error = ''
        self._source_page_id = next((p.get('id', '') for p in self._pages
                                     if any(n.get('uid') == node.get('uid') for n in (p.get('nodes') or [])
                                            if isinstance(n, dict)) and node.get('uid')), '')
        if not self._source_page_id and self._pages:
            self._source_page_id = self._pages[0].get('id', '')
        previous = self._data['activeId']
        self._data = dict(_DEFAULTS)
        self._data.update({
            'activeId': node.get('uid') or '',
            'activeKind': node.get('kind') or '',
            'activeLabel': node.get('label') or node.get('caption') or '',
            'trigger': event.get('trigger') if event.get('trigger') in TRIGGERS else 'click',
            'targetType': event.get('targetType') if event.get('targetType') in ACTIONS else '',
            'targetPageId': str(event.get('targetPageId') or ''),
            'targetId': str(event.get('targetId') or ''),
            'visibility': 'hidden' if node.get('hidden') else 'canvas' if node.get('canvasHidden') else 'visible',
            'motionPreset': node.get('motionPreset') if node.get('motionPreset') in dict(MOTION_PRESETS) else '',
        })
        self._data['duration'] = self._int(node.get('duration'), 600, 0, 10000)
        for key in ('state', 'position'):
            raw = behaviour.get(key)
            if raw in OPTIONS[key]:
                self._data['componentState' if key == 'state' else key] = raw
        if behaviour.get('feedback') is True:
            self._data['feedback'] = True
        if self._data['position'] == 'sticky':
            self._data['inset'] = self._int(behaviour.get('inset'), 0, 0, 999)
            self._data['edge'] = 'bottom' if behaviour.get('edge') == 'bottom' else 'top'
        self._finish()
        self.stateChanged.emit()
        if previous != self._data['activeId']:
            self.activeChanged.emit()

    @Slot(str, str, result=bool)
    def set(self, key, value):
        """Validate and apply one bound field; notifies ``stateChanged``."""
        if key not in _DEFAULTS or key.startswith('active'):
            return False
        if key in ('trigger',):
            if value not in TRIGGERS:
                return False
            self._data[key] = value
            if value in MOMENTARY_TRIGGERS and self._data['targetType'] not in MOMENTARY_ACTIONS:
                self._data['targetType'] = ''     # hover/press only run reversible actions
        elif key in ('targetType',):
            if value and value not in ACTIONS:
                return False
            self._data[key] = value
            self._data['targetId'] = ''           # a new action needs a new target
            self._data['targetPageId'] = ''
        elif key == 'targetPageId':
            if self._data['targetType'] in ITEM_SCOPED_ACTIONS and value and self._source_page_id and value != self._source_page_id:
                self._error = f'{self._data["targetType"]} item targets must be on the same page ({self._source_page_id})'
                self.stateChanged.emit()
                return False
            self._data[key] = str(value)
            self._data['targetId'] = ''
        elif key in ('targetId', 'motionPreset'):
            allowed = dict(MOTION_PRESETS) if key == 'motionPreset' else None
            if allowed is not None and value and value not in allowed:
                return False
            self._data[key] = str(value)
        elif key in ('position', 'componentState'):
            allowed = dict(POSITIONS) if key == 'position' else dict.fromkeys(OPTIONS['state'])
            if value not in allowed:
                return False
            self._data[key] = value
        elif key == 'edge':
            if value not in ('top', 'bottom'):
                return False
            self._data[key] = value
        elif key == 'visibility':
            if value not in dict(VISIBILITY):
                return False
            self._data[key] = value
        elif key == 'inset':
            self._data[key] = self._int(value, 0, 0, 999)
        elif key == 'duration':
            self._data[key] = self._int(value, 600, 0, 10000)
        elif key == 'feedback':
            self._data[key] = str(value).lower() in ('1', 'true', 'yes')
        else:
            return False
        self._error = ''
        self._finish()
        self.stateChanged.emit()
        return True

    # ---- commit into the saved node format -----------------------------
    @Slot(str, result=str)
    def commit(self, node_json):
        """Return the node record with the bound state written into it.

        The event blob keeps every field the Interactions tab owns and only
        replaces the trigger/target keys mirrored here; the behaviour blob is
        merged the same way, so overflow/sizing choices survive.
        """
        try:
            node = _outer_json(node_json, 'node', {})
            if not isinstance(node, dict):
                raise TwinDecodeError('Node must be a JSON object')
            event = dict(_blob(node, 'event', 'eventJson'))
            behaviour = dict(_blob(node, 'behaviour', 'behaviourJson'))
            handoff = dict(_blob(node, 'handoff', 'handoffJson'))
        except TwinDecodeError as exc:
            return self._commit_error(str(exc))
        self._error = ''
        event['trigger'] = self._data['trigger']
        event['targetType'] = self._data['targetType']
        if self._data['targetType'] in ('page',):
            event['targetPageId'] = self._data['targetPageId']
            event['targetId'] = self._data['targetPageId']
        elif ACTION_TARGETS.get(self._data['targetType']):
            event['targetPageId'] = self._data['targetPageId'] or (self._source_page_id
                if self._data['targetType'] in ITEM_SCOPED_ACTIONS else '')
            event['targetId'] = self._data['targetId']
        else:
            event.pop('targetPageId', None)
            event.pop('targetId', None)
        # No action means no interaction record at all (same as the Interactions tab).
        clean = event if self._data['targetType'] else {}
        node['event'] = clean
        node['eventJson'] = json.dumps(clean, separators=(',', ':'))
        behaviour.update({
            'state': self._data['componentState'], 'feedback': self._data['feedback'],
            'position': self._data['position'],
        })
        if self._data['position'] == 'sticky':
            behaviour['inset'] = self._data['inset']
            behaviour['edge'] = self._data['edge']
        node['behaviour'] = behaviour
        node['behaviourJson'] = json.dumps(behaviour, separators=(',', ':'))
        node['handoff'] = handoff
        node['handoffJson'] = json.dumps(handoff, separators=(',', ':'))
        node['hidden'] = self._data['visibility'] == 'hidden'
        node['canvasHidden'] = self._data['visibility'] == 'canvas'
        node['motionPreset'] = self._data['motionPreset']
        node['duration'] = self._data['duration']
        self.stateChanged.emit()
        return json.dumps(node)

    # ---- picker models -------------------------------------------------
    @Slot(result=str)
    def triggers(self):
        return json.dumps([{'id': t, 'name': TRIGGER_NAMES[t]} for t in TRIGGERS])

    @Slot(result=str)
    def actions(self):
        return json.dumps([{'id': '', 'name': 'Do nothing', 'target': ''}] +
                          [{'id': a, 'name': ACTION_NAMES[a], 'target': ACTION_TARGETS.get(a, '')}
                           for a in ACTIONS])

    @Slot(result=str)
    def motionPresets(self):
        return json.dumps([[name, preset] for preset, name in
                           (('', 'No motion'),) + MOTION_PRESETS])

    @Slot(result=str)
    def visibilityOptions(self):
        return json.dumps([{'id': i, 'name': n} for i, n in VISIBILITY])

    @Slot(result=str)
    def positionOptions(self):
        return json.dumps([{'id': i, 'name': n} for i, n in POSITIONS])

    @Slot(str, result=str)
    def targets(self, pages_json):
        """Anchorable item/section ids on the target page, from the project model."""
        try:
            pages = _outer_json(pages_json, 'pages', self._pages)
            if not isinstance(pages, list) or any(not isinstance(p, dict) for p in pages):
                raise TwinDecodeError('Pages must be a JSON array of objects')
        except TwinDecodeError as exc:
            message = str(exc)
            if self._error != message:
                self._error = message
                self.stateChanged.emit()
            return '[]'
        target = self._data['targetType']
        if target in ITEM_SCOPED_ACTIONS:
            source_page = next((p.get('id', '') for p in pages if any(
                isinstance(n, dict) and n.get('uid') == self._data['activeId']
                for n in (p.get('nodes') or []))), '') if self._data['activeId'] else ''
            page_id = source_page or self._source_page_id or (pages[0].get('id', '') if pages else '')
        else:
            page_id = self._data['targetPageId'] or (pages[0].get('id', '') if pages else '')
        allow_self = ACTION_TARGETS.get(target) == 'pageItem' or target in ALLOW_SELF_ACTIONS
        out = []
        for page in pages:
            if page.get('id') != page_id:
                continue
            for node in page.get('nodes') or []:
                uid = node.get('uid')
                if not uid or node.get('hidden') or node.get('canvasHidden'):
                    continue
                # Real targets only: Groups and Design Sections export no anchor
                # (ActionEditor.candidates keeps the same rule for the dialog).
                if node.get('kind') in ('Group', 'Design Section'):
                    continue
                if not allow_self and uid == self._data['activeId']:
                    continue
                name = node.get('label') or node.get('caption') or node.get('kind') or uid
                out.append({'id': uid, 'name': f"{name} \u00b7 {uid}", 'kind': node.get('kind', '')})
        return json.dumps(out)

    # ---- helpers -------------------------------------------------------
    def _fail(self, message):
        previous = self._data['activeId']
        self._error = message
        self._data = dict(_DEFAULTS)
        self._summary = ''
        self.stateChanged.emit()
        if previous:
            self.activeChanged.emit()

    def _commit_error(self, message):
        self._error = message
        self.stateChanged.emit()
        return json.dumps({'error': message})

    @staticmethod
    def _int(value, fallback, low, high):
        try:
            return max(low, min(high, int(float(value))))
        except (ValueError, TypeError):
            return fallback

    def _finish(self):
        parts = []
        event = {'trigger': self._data['trigger'], 'targetType': self._data['targetType'],
                 'targetPageId': self._data['targetPageId'], 'targetId': self._data['targetId']}
        from .design_ir import action_summary
        labels = {self._data['targetId']: self._data['targetId']}
        page_names = {p.get('id'): p.get('name', '') for p in self._pages}
        labels.update({n.get('uid'): (n.get('label') or n.get('caption') or n.get('uid'))
                       for p in self._pages for n in (p.get('nodes') or []) if n.get('uid')})
        line = action_summary(event, page_names, labels) if self._data['targetType'] else ''
        if line:
            parts.append(line)
        if self._data['position'] == 'sticky':
            parts.append(f"Sticky {self._data['edge']} {self._data['inset']}px")
        elif self._data['position'] == 'fixed':
            parts.append('Fixed')
        if self._data['componentState'] != 'default':
            parts.append(f"State: {self._data['componentState']}")
        if self._data['visibility'] != 'visible':
            parts.append('Hidden' if self._data['visibility'] == 'hidden' else 'Canvas-hidden')
        if self._data['motionPreset']:
            parts.append(f"{dict(MOTION_PRESETS).get(self._data['motionPreset'], '')} {self._data['duration']}ms")
        self._summary = ' \u00b7 '.join(parts)
