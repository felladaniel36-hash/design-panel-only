"""StackApproval QML bridge contract (Step 11 bonus)."""
import json

from design_editor.stack_approval import StackApproval


def test_stack_approval_contract(qapp):
    approval = StackApproval(qapp)
    full = json.loads(approval.resolve('HTML + CSS + JavaScript'))
    assert full['approved'] is True
    assert full['tier'] == 'full'
    handoff = json.loads(approval.resolve(''))
    assert handoff['approved'] is False
    assert handoff['tier'] == 'handoff_only'
