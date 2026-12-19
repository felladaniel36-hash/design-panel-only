"""Pure page hierarchy and prototype-target validation shared by project and export."""
from .prototype_actions import ACTIONS, ITEM_SCOPED_ACTIONS, SCHEMA
from .twins import canonical_node_twins

ACTION_TARGETS = {a['id']: (a.get('target') or '') for a in SCHEMA['actions']}


class ProjectIOError(Exception):
    """Malformed, corrupt or internally inconsistent project file."""


def _validate_hierarchy(page, nodes_by_uid):
    """Reject dangling, self and cyclic parent links in this page's scene graph."""
    for uid, node in nodes_by_uid.items():
        parent = node.get('parentUid')
        if not parent:
            continue
        if parent == uid:
            raise ProjectIOError(f"Page {page['id']}: node {uid!r} cannot parent itself (self-parent)")
        if not isinstance(parent, str) or parent not in nodes_by_uid:
            raise ProjectIOError(f"Page {page['id']}: node {uid!r} references missing parentUid {parent!r}")
    checked = set()
    for uid in nodes_by_uid:
        if uid in checked:
            continue
        path, positions = [], {}
        cursor = uid
        while cursor and cursor not in checked:
            if cursor in positions:
                cycle = path[positions[cursor]:] + [cursor]
                raise ProjectIOError(f"Page {page['id']}: parentUid cycle detected: {' -> '.join(cycle)}")
            positions[cursor] = len(path)
            path.append(cursor)
            cursor = nodes_by_uid[cursor].get('parentUid')
        checked.update(path)


def _validate_events(doc, page_ids, uids_by_page):
    warnings = []
    for page in doc['pages']:
        page_id = page['id']
        for node in page['nodes']:
            event = node['event']
            if not event:
                continue
            uid = node.get('uid', '?')
            action = event.get('targetType', '')
            if action and (not isinstance(action, str) or action not in ACTIONS):
                raise ProjectIOError(f'Node {uid}: unknown action {action!r}')
            target = ACTION_TARGETS.get(action, '')
            target_page = event.get('targetPageId') or ''
            target_id = event.get('targetId') or ''
            else_page = event.get('elsePageId')
            if else_page and (not isinstance(else_page, str) or else_page not in page_ids):
                warnings.append(f'Node {uid}: unknown elsePageId {else_page!r} (missing page)')
            resolved = None
            if action in ITEM_SCOPED_ACTIONS or target in ('item', 'pageItem'):
                if target_page and (not isinstance(target_page, str) or target_page not in page_ids):
                    raise ProjectIOError(f'Node {uid}: {action} references missing page {target_page!r} '
                                         '(cross-page item targets must stay on the same page)')
                if target_page and target_page != page_id:
                    raise ProjectIOError(
                        f'Node {uid}: {action} has a cross-page item target ({target_page!r}); '
                        f'item targets must be on the same page ({page_id!r})')
                if target_id and (not isinstance(target_id, str) or target_id not in uids_by_page[page_id]):
                    if action == 'anchor':
                        raise ProjectIOError(f'Node {uid}: jump target {target_id!r} is not an item of page {page_id}')
                    raise ProjectIOError(f'Node {uid}: {action} target {target_id!r} is not an item of page {page_id}')
                if not target_id:
                    if action == 'anchor':
                        raise ProjectIOError(f'Node {uid}: jump target {target_id or "?"!r} is not an item of page {page_id}')
                    warnings.append(
                        f'Node {uid}: {action} has no target item; it will do nothing when clicked'
                        + (' (toast messages need a hidden target element)' if action == 'toast' else ''))
                resolved = uids_by_page[page_id].get(target_id) if isinstance(target_id, str) else None
            elif target == 'page':
                if not isinstance(target_page, str) or target_page not in page_ids:
                    raise ProjectIOError(f'Node {uid}: {action} references missing page {target_page or "?"!r}')
            if resolved is not None:
                if resolved.get('hidden'):
                    warnings.append(f'Node {uid}: action target {target_id!r} is hidden everywhere and is dropped from exports')
                if resolved.get('canvasHidden'):
                    warnings.append(
                        f"Node {uid}: action target {target_id!r} is hidden on canvas and is "
                        "dropped from canvas exports (author overlay targets visible; the "
                        "prototype runtime hides them until triggered)")
                if resolved.get('kind') in ('Group', 'Design Section'):
                    warnings.append(f"Node {uid}: action target {target_id!r} is a {resolved['kind']} and exports no anchor")
    return warnings


def validate_scene(pages):
    """Validate hierarchy and interaction references without requiring project metadata."""
    normalized = []
    for page in pages:
        if not isinstance(page, dict):
            continue
        normalized.append(dict(page, nodes=[canonical_node_twins(n) for n in page.get('nodes') or []
                                             if isinstance(n, dict)]))
    page_ids = {p.get('id') for p in normalized if p.get('id')}
    uids_by_page = {}
    for page in normalized:
        pid = page.get('id')
        if not pid:
            continue
        nodes = {}
        for node in page['nodes']:
            uid = node.get('uid')
            if not uid:
                continue
            if uid in nodes:
                raise ProjectIOError(f'Page {pid}: duplicate node id {uid}')
            nodes[uid] = node
        uids_by_page[pid] = nodes
        _validate_hierarchy(page, nodes)
    return _validate_events({'pages': normalized}, page_ids, uids_by_page)
