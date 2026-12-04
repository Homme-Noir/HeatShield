"""US10a criterion 1: staff can create a request, change its status and book a place with the AI
adapter disabled or failing, because none of those depend on triage.

The adapter list is replaced with one that raises, as if the live AI were broken; triage itself
falls back or fails, but the manual actions are unaffected.
"""

from unittest.mock import patch

import pytest
from booking_helpers import book


class BrokenAdapter:
    def triage(self, request, centres):
        raise RuntimeError("AI provider is down")


@pytest.fixture
def broken_ai():
    with patch("heatshield_api.features.suggestions.routes._adapters", return_value=[BrokenAdapter()]) as adapters:
        yield adapters


def manual_flow(client, staff, centre_id):
    body = {"requester_name": "Test Resident", "area": "North", "description": "Needs a cool place this afternoon"}
    created = client.post("/support-requests", json=body, headers=staff)
    assert created.status_code == 201
    request_id = created.get_json()["id"]
    changed = client.patch(f"/support-requests/{request_id}", json={"status": "in_progress"}, headers=staff)
    assert changed.status_code == 200
    assert changed.get_json()["status"] == "in_progress"
    booked = book(client, staff, centre_id, request_id)
    assert booked.status_code == 201
    return request_id


def test_manual_actions_work_when_the_ai_adapter_raises(client, staff, riverside, broken_ai):
    manual_flow(client, staff, riverside)
    broken_ai.assert_not_called()  # none of the manual actions even asks for the AI


def test_manual_actions_work_when_live_ai_is_enabled_but_unconfigured(app, client, staff, riverside):
    app.config.update(HEATSHIELD_LIVE_AI_ENABLED=True, HEATSHIELD_LIVE_AI_API_KEY="", HEATSHIELD_FICTIONAL_DEMO=False)
    manual_flow(client, staff, riverside)


def test_a_broken_ai_adapter_does_not_block_the_request_it_was_asked_about(client, staff, riverside, broken_ai):
    request_id = manual_flow(client, staff, riverside)
    triage = client.post("/suggestions", json={"support_request_id": request_id}, headers=staff)
    assert triage.status_code == 500  # the UI turns this into the "AI unavailable" message (US10a criterion 2)
    after = client.get(f"/support-requests/{request_id}", headers=staff).get_json()
    assert after["status"] == "in_progress"
