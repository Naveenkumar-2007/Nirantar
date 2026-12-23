import pytest

from nirantar.agents.conductor import contact_action


@pytest.mark.parametrize("status", ["failed", "denied", "pending_approval", "in_progress", "executed"])
def test_link_creation_cannot_count_as_contact(status):
    actions = [{"tool": "gateway.create_payment_link", "status": "executed", "action_id": "link"},
               {"tool": "comms.send_whatsapp", "status": status, "action_id": "message"}]
    ref = contact_action({"chosen_arm": "whatsapp", "assigned_arm": "treatment", "action_results": actions})
    assert ref == ("message" if status == "executed" else None)
    assert contact_action({"chosen_arm": "whatsapp", "assigned_arm": "holdout", "action_results": actions}) is None
