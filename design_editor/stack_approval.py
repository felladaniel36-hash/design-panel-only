"""Stack approval gate exposed to QML.

``stack_registry.resolve_stack`` is the single source of export capability; this
controller is the thin Qt bridge the setup dialog reads so the Create button can
stay disabled until the selection is approved, and so the dialog can show the
capability tier, missing roles and warnings instead of a silent plain-HTML
fallback.
"""
import json

from PySide6.QtCore import QObject, Slot

from . import stack_registry


class StackApproval(QObject):
    """Resolve a technology selection into an approval contract for QML."""

    @Slot(str, str, bool, result=str)
    def resolve(self, selection, mode='Web app', static_no_js=False):
        """JSON approval contract for a stack label.

        Returns ``{'approved', 'tier', 'missing_roles', 'warnings', 'plan'}``
        with the tier as a plain string so QML can compare it directly.
        """
        try:
            result = stack_registry.resolve_stack(selection, mode, bool(static_no_js))
        except Exception as exc:  # pragma: no cover - defensive boundary
            return json.dumps({
                'approved': False, 'tier': 'handoff_only', 'missing_roles': [],
                'warnings': [f'Stack resolution failed: {exc}'],
                'plan': {'selected': [], 'notes': []},
            })
        plan = dict(result['plan'])
        plan['selected'] = list(plan.get('selected') or [])
        plan['notes'] = [str(n) for n in (plan.get('notes') or [])]
        return json.dumps({
            'approved': bool(result['approved']),
            'tier': result['tier'].value,
            'missing_roles': list(result['missing_roles']),
            'warnings': [str(w) for w in result['warnings']],
            'plan': plan,
        })

    @Slot(str, result=str)
    def catalog(self):
        """Display metadata for the dialog list (name, initials, colour, ...)."""
        from pathlib import Path
        source = Path(__file__).with_name('catalog.js').read_text(encoding='utf-8')
        marker = source.index('var entries')
        start = source.index('[', marker)
        depth = 0
        for i in range(start, len(source)):
            char = source[i]
            if char == '[':
                depth += 1
            elif char == ']':
                depth -= 1
                if depth == 0:
                    return source[start:i + 1]
        raise RuntimeError('catalog.js entries array not terminated')
