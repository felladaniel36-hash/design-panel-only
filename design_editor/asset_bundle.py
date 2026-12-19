"""Stable asset identities and materialization helpers for project/source export."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from .asset_format import svg_icon


def local_path(value):
    """Accept ordinary paths and file URLs (including percent-encoded QML paths)."""
    if isinstance(value, Path):
        return value
    raw = str(value or '')
    if raw.startswith('file:'):
        parsed = urlsplit(raw)
        raw = unquote(parsed.path)
        if parsed.netloc and parsed.netloc not in ('localhost', ''):
            raw = f'//{parsed.netloc}{raw}'
    return Path(raw)


def resolve_asset_file(source, project_dir=None):
    path = local_path(source)
    if not path.is_absolute() and project_dir:
        path = local_path(project_dir) / path
    return path


def asset_id(entry):
    return str(entry.get('id') or entry.get('name') or '') if isinstance(entry, dict) else ''


def _alias(entry):
    name = str(entry.get('name') or '')
    provider = str(entry.get('provider') or '')
    return name, f'{provider}:{name}' if provider and name else ''


def merge_assets(top, pages):
    """Return ordered (asset, scene node) pairs; top metadata wins, scene SVG fills gaps."""
    top_entries, by_id, aliases = [], {}, {}

    def remember(entry):
        aid = asset_id(entry)
        if not aid:
            return ''
        if aid in by_id:
            old = by_id[aid]
            for key, value in entry.items():
                if old.get(key) in (None, '') and value not in (None, ''):
                    old[key] = value
        else:
            by_id[aid] = dict(entry, id=aid)
            top_entries.append(aid)
        name, qualified = _alias(by_id[aid])
        if name and name not in aliases:
            aliases[name] = aid
        if qualified and qualified not in aliases:
            aliases[qualified] = aid
        return aid

    for entry in top or []:
        if isinstance(entry, dict):
            remember(entry)

    scene_order, scene_nodes = [], {}
    for page in pages:
        for node in page.get('nodes') or []:
            if not isinstance(node, dict):
                continue
            name = str(node.get('assetName') or '')
            if not name:
                continue
            provider = str(node.get('assetProvider') or '')
            qualified = f'{provider}:{name}'
            aid = (qualified if qualified in by_id else aliases.get(qualified) or aliases.get(name)
                   or (name if name in by_id else qualified))
            if aid not in by_id:
                by_id[aid] = {'id': aid, 'name': name, 'provider': provider}
            entry = by_id[aid]
            if not entry.get('name'):
                entry['name'] = name
            if not entry.get('provider') and provider:
                entry['provider'] = provider
            if not entry.get('svg') and node.get('assetSvg'):
                entry['svg'] = node['assetSvg']
            if aid not in scene_order:
                scene_order.append(aid)
                scene_nodes[aid] = node
            elif not scene_nodes[aid].get('assetSvg') and node.get('assetSvg'):
                scene_nodes[aid] = node
    order = scene_order + [aid for aid in top_entries if aid not in scene_nodes]
    return [(by_id[aid], scene_nodes.get(aid)) for aid in order]


def svg_document(source, node=None):
    """Keep standalone SVG intact; wrap scene fragments with the existing icon rules."""
    if not isinstance(source, str) or not source.strip():
        return ''
    if re.match(r'^\s*(?:<\?xml.*?\?>\s*)?(?:<!--.*?-->\s*)*<svg(?:\s|>)', source.lstrip('\ufeff'), re.I | re.S):
        return source
    node = node or {}
    try:
        # Preserve the existing scene bundle's 2px icon treatment; rendering on
        # the canvas still uses each node's own stroke independently.
        return svg_icon(source, node.get('tint') or '#334155', 2)
    except (ValueError, TypeError, SyntaxError):
        return ''


def unique_asset_path(filename, used):
    """Allocate a safe basename without overwriting an earlier asset or the index."""
    name = str(filename or '').replace('\\', '/').rsplit('/', 1)[-1].strip()
    if name in ('', '.', '..'):
        name = 'asset'
    path = Path(name)
    stem, suffix = path.stem, path.suffix
    candidate = name
    counter = 2
    while f'assets/{candidate}'.casefold() in used:
        candidate = f'{stem}-{counter}{suffix}'
        counter += 1
    relative = f'assets/{candidate}'
    used.add(relative.casefold())
    return relative
