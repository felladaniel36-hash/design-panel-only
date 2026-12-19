"""Shared reconciliation for canonical metadata and QML JSON transport twins."""
from __future__ import annotations

import json
from typing import Any


TWIN_KEYS = (('event', 'eventJson'), ('behaviour', 'behaviourJson'), ('handoff', 'handoffJson'))


class TwinDecodeError(ValueError):
    """A transport twin is malformed or is not a JSON object."""


def decode_twin_string(raw: Any, field_name: str) -> dict[str, Any] | None:
    """Decode a transport twin; empty/absent values mean no override."""
    if raw is None:
        return None
    if isinstance(raw, dict):
        return dict(raw)
    if not isinstance(raw, str):
        raise TwinDecodeError(f'{field_name} must be a JSON string or dict, got {type(raw).__name__}')
    text = raw.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TwinDecodeError(f'Malformed {field_name}: {exc.msg}') from exc
    if not isinstance(parsed, dict):
        raise TwinDecodeError(f'{field_name} must decode to a JSON object')
    return parsed


def reconcile_twin(canonical_obj: Any, twin_str: Any, field_name: str,
                   *, prefer_string_over_canonical: bool = True) -> dict[str, Any]:
    """Merge one metadata pair; the string wins conflicting keys by default.

    Canonical-only keys survive, so a partial QML writer cannot erase unrelated
    metadata. Empty/whitespace strings mean no override; malformed strings fail.
    """
    canon = dict(canonical_obj) if isinstance(canonical_obj, dict) else {}
    parsed = decode_twin_string(twin_str, field_name)
    if parsed is None:
        return canon
    if prefer_string_over_canonical:
        return {**canon, **parsed}
    return {**parsed, **canon}


def node_twins(node: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Read all three pairs, adding the node UID to any decode error."""
    result = {}
    for key, twin in TWIN_KEYS:
        try:
            result[key] = reconcile_twin(node.get(key), node.get(twin), twin)
        except TwinDecodeError as exc:
            raise TwinDecodeError(f"Node {node.get('uid', '?')}: {exc}") from exc
    return result


def canonical_node_twins(node: dict[str, Any]) -> dict[str, Any]:
    """Return a copy with dictionary roles reconciled and transport roles removed."""
    out = dict(node)
    values = node_twins(node)
    for key, twin in TWIN_KEYS:
        out[key] = values[key]
        out.pop(twin, None)
    return out
