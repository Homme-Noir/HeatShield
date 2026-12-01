"""Tests for staff approving, editing or rejecting AI suggestions (US08c).

Criteria: approving confirms the suggested category and priority on the request, books any
suggested centre (re-checked as US08d requires) and adds the approval to the audit trail; editing
confirms the edited values and the trail shows the edit; rejecting leaves the record unchanged and
the trail records the rejection. A refused approval changes nothing at all.
"""

import pytest
from booking_helpers import book, booking_count, new_support_request, set_centre_open

HEAT = "Flat is very hot and the fan has stopped"


def make_suggestion(client, staff, area="North", description=HEAT):
    body = {"requester_name": "Test Resident", "area": area, "description": description}
    request_id = client.post("/support-requests", json=body, headers=staff).get_json()["id"]
    return client.post("/suggestions", json={"support_request_id": request_id}, headers=staff).get_json()


def decide(client, headers, suggestion_id, action, body=None):
    return client.post(f"/suggestions/{suggestion_id}/{action}", json=body if body is not None else {}, headers=headers)


def record_of(client, staff, suggestion):
    return client.get(f"/support-requests/{suggestion['support_request_id']}", headers=staff).get_json()


def trail(client, staff, item_type, item_id):
    return client.get(f"/audit?item_type={item_type}&item_id={item_id}", headers=staff).get_json()


def actions(client, staff, suggestion):
    return [e["action"] for e in trail(client, staff, "suggestion", suggestion["id"])]


# Criterion 1: approve


def test_approving_confirms_category_and_priority_on_the_record(client, staff):
    suggestion = make_suggestion(client, staff)

    response = decide(client, staff, suggestion["id"], "approve")

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "approved"
    assert body["decided_by"] == "sam"
    record = record_of(client, staff, suggestion)
    assert (record["category"], record["priority"]) == (suggestion["category"], suggestion["priority"])


def test_approving_books_the_suggested_centre(client, staff, riverside):
    suggestion = make_suggestion(client, staff)
    assert suggestion["centre_id"] == riverside

    booking = decide(client, staff, suggestion["id"], "approve").get_json()["booking"]

    assert booking["centre_id"] == riverside
    assert booking["support_request_id"] == suggestion["support_request_id"]
    assert booking["status"] == "active"
    assert booking["created_by"] == "sam"


def test_approving_a_suggestion_without_a_centre_books_nothing(app, client, staff):
    suggestion = make_suggestion(client, staff, description="Please check on my neighbour, she lives alone.")
    assert suggestion["centre_id"] is None

    body = decide(client, staff, suggestion["id"], "approve").get_json()

    assert body["booking"] is None
    assert booking_count(app) == 0
    assert record_of(client, staff, suggestion)["category"] == "welfare_check"


def test_approval_is_added_to_the_audit_trail(client, staff):
    suggestion = make_suggestion(client, staff)

    decide(client, staff, suggestion["id"], "approve")

    [approval] = [e for e in trail(client, staff, "suggestion", suggestion["id"]) if e["action"] == "approved"]
    assert approval["actor"] == "sam"
    assert approval["new_value"]["category"] == suggestion["category"]
    request_trail = trail(client, staff, "support_request", suggestion["support_request_id"])
    # Approval books a place, and booking a pending request moves it to in_progress (US07c).
    assert [e["action"] for e in request_trail] == ["confirmed_from_suggestion", "status_changed"]
    assert request_trail[0]["old_value"] == {"category": "other", "priority": "medium"}


def test_approval_refused_when_centre_filled_since_changes_nothing(app, client, staff, old_mill):
    suggestion = make_suggestion(client, staff, area="East")  # Old Mill (East, 2 places) has space now
    assert suggestion["centre_id"] == old_mill
    book(client, staff, old_mill, new_support_request(client, staff))
    book(client, staff, old_mill, new_support_request(client, staff))
    bookings_before = booking_count(app)

    response = decide(client, staff, suggestion["id"], "approve")

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is full"}  # same as POST /bookings (US04b, US08d)
    assert client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"] == "pending"
    record = record_of(client, staff, suggestion)
    assert (record["category"], record["priority"]) == ("other", "medium")
    assert booking_count(app) == bookings_before
    assert actions(client, staff, suggestion) == ["created"]
    assert trail(client, staff, "support_request", suggestion["support_request_id"]) == []


def test_approval_refused_when_centre_closed_since_changes_nothing(app, client, staff, riverside):
    suggestion = make_suggestion(client, staff)
    set_centre_open(app, riverside, False)

    response = decide(client, staff, suggestion["id"], "approve")

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is closed"}
    assert client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"] == "pending"
    assert booking_count(app) == 0
    assert actions(client, staff, suggestion) == ["created"]


# Criterion 2: edit


def test_editing_confirms_the_edited_values_and_the_trail_shows_the_edit(client, staff):
    suggestion = make_suggestion(client, staff)

    response = decide(client, staff, suggestion["id"], "edit", {"category": "welfare_check", "priority": "low"})

    assert response.status_code == 200
    assert response.get_json()["status"] == "edited"
    record = record_of(client, staff, suggestion)
    assert (record["category"], record["priority"]) == ("welfare_check", "low")
    [edit] = [e for e in trail(client, staff, "suggestion", suggestion["id"]) if e["action"] == "edited"]
    assert edit["old_value"]["category"] == suggestion["category"]
    assert edit["new_value"]["category"] == "welfare_check"
    assert edit["new_value"]["priority"] == "low"


def test_editing_the_centre_books_the_chosen_centre(client, staff, old_mill):
    suggestion = make_suggestion(client, staff)

    booking = decide(client, staff, suggestion["id"], "edit", {"centre_id": old_mill}).get_json()["booking"]

    assert booking["centre_id"] == old_mill


def test_editing_the_centre_to_none_books_nothing(app, client, staff):
    suggestion = make_suggestion(client, staff)

    body = decide(client, staff, suggestion["id"], "edit", {"centre_id": None}).get_json()

    assert body["booking"] is None
    assert booking_count(app) == 0


def test_editing_to_a_closed_centre_is_refused_and_changes_nothing(app, client, staff, chapel):
    suggestion = make_suggestion(client, staff)

    response = decide(client, staff, suggestion["id"], "edit", {"centre_id": chapel, "priority": "low"})

    assert response.status_code == 409
    assert record_of(client, staff, suggestion)["priority"] == "medium"
    assert booking_count(app) == 0
    assert actions(client, staff, suggestion) == ["created"]


@pytest.mark.parametrize(
    "body",
    [{}, {"category": "medical"}, {"priority": "urgent"}, {"centre_id": "2"}, {"centre_id": 0}, {"colour": "red"}],
)
def test_invalid_edit_is_400_and_changes_nothing(client, staff, body):
    suggestion = make_suggestion(client, staff)

    assert decide(client, staff, suggestion["id"], "edit", body).status_code == 400
    assert client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"] == "pending"


def test_editing_to_an_unknown_centre_is_404(client, staff):
    suggestion = make_suggestion(client, staff)

    assert decide(client, staff, suggestion["id"], "edit", {"centre_id": 9999}).status_code == 404


# Criterion 3: reject


def test_rejecting_leaves_the_record_unchanged_and_is_audited(app, client, staff):
    suggestion = make_suggestion(client, staff)

    response = decide(client, staff, suggestion["id"], "reject", {"reason": "Resident already moved"})

    assert response.status_code == 200
    assert response.get_json()["status"] == "rejected"
    record = record_of(client, staff, suggestion)
    assert (record["category"], record["priority"], record["status"]) == ("other", "medium", "pending")
    assert booking_count(app) == 0
    [rejection] = [e for e in trail(client, staff, "suggestion", suggestion["id"]) if e["action"] == "rejected"]
    assert rejection["actor"] == "sam"
    assert rejection["new_value"] == {"reason": "Resident already moved"}


def test_rejecting_without_a_reason_is_allowed(client, staff):
    suggestion = make_suggestion(client, staff)

    assert decide(client, staff, suggestion["id"], "reject").status_code == 200


def test_reject_rejects_unknown_fields(client, staff):
    suggestion = make_suggestion(client, staff)

    assert decide(client, staff, suggestion["id"], "reject", {"category": "other"}).status_code == 400


# Only one decision, only by staff


@pytest.mark.parametrize("first", ["approve", "edit", "reject"])
@pytest.mark.parametrize("second", ["approve", "edit", "reject"])
def test_a_decided_suggestion_cannot_be_decided_again(client, staff, first, second):
    suggestion = make_suggestion(client, staff, description="Please check on my neighbour, she lives alone.")
    body = {"priority": "high"} if first == "edit" else {}
    assert decide(client, staff, suggestion["id"], first, body).status_code == 200

    response = decide(client, staff, suggestion["id"], second, {"priority": "low"} if second == "edit" else {})

    assert response.status_code == 409
    assert response.get_json() == {"error": "Suggestion has already been decided"}


def test_decided_suggestions_leave_the_pending_list(client, staff):
    suggestion = make_suggestion(client, staff)
    decide(client, staff, suggestion["id"], "reject")

    assert client.get("/suggestions?status=pending", headers=staff).get_json() == []


def test_unknown_suggestion_is_404(client, staff):
    assert decide(client, staff, 9999, "approve").status_code == 404


@pytest.mark.parametrize("action", ["approve", "edit", "reject"])
def test_only_staff_can_decide_and_refusals_change_nothing(app, client, staff, non_staff, action):
    suggestion = make_suggestion(client, staff)
    body = {"priority": "low"} if action == "edit" else {}

    assert decide(client, non_staff, suggestion["id"], action, body).status_code == 403
    assert client.post(f"/suggestions/{suggestion['id']}/{action}", json=body).status_code == 401
    assert client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"] == "pending"
    assert booking_count(app) == 0


def test_refused_approval_leaves_nothing_half_done_for_code_in_the_same_session(app, client, staff, old_mill):
    """Called directly (not over HTTP), a refusal must still roll back the staged changes."""
    from heatshield_api.features.suggestions import Suggestion, approve_suggestion
    from heatshield_api.features.support_requests import SupportRequest
    from heatshield_api.shared.db import db
    from heatshield_api.shared.errors import ConflictError

    suggestion = make_suggestion(client, staff, area="East")
    book(client, staff, old_mill, new_support_request(client, staff))
    book(client, staff, old_mill, new_support_request(client, staff))

    with app.app_context():
        with pytest.raises(ConflictError):
            approve_suggestion(suggestion["id"], {}, decided_by="sam")
        assert db.session.get(Suggestion, suggestion["id"]).status == "pending"
        assert db.session.get(SupportRequest, suggestion["support_request_id"]).category == "other"
        assert not db.session.dirty and not db.session.new


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_a_body_that_is_not_a_json_object_is_400(client, staff, action):
    suggestion = make_suggestion(client, staff)

    response = client.post(f"/suggestions/{suggestion['id']}/{action}", json=[1, 2], headers=staff)

    assert response.status_code == 400
    assert client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"] == "pending"
