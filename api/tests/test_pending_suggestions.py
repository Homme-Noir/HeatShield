"""Tests for keeping AI suggestions pending and separate from confirmed records (US08b).

Criterion 1: when a suggestion is saved it is pending, and no confirmed field (the request's
category, priority or status, or any booking) has changed. Criterion 2 (labelled AI-generated when
viewed) is covered at the API level by ``ai_generated`` and ``source_label``; there is no page yet.
"""

from booking_helpers import booking_count, new_support_request


def suggest(client, staff, request_id):
    return client.post("/suggestions", json={"support_request_id": request_id}, headers=staff)


def heat_request(client, staff):
    body = {"requester_name": "Test Resident", "area": "North", "description": "Very hot flat, needs cooling"}
    return client.post("/support-requests", json=body, headers=staff).get_json()


def test_new_suggestion_is_pending(client, staff):
    response = suggest(client, staff, heat_request(client, staff)["id"])

    assert response.status_code == 201
    assert response.get_json()["status"] == "pending"


def test_suggestion_changes_no_confirmed_field(app, client, staff):
    request = heat_request(client, staff)

    suggestion = suggest(client, staff, request["id"]).get_json()
    after = client.get(f"/support-requests/{request['id']}", headers=staff).get_json()

    assert suggestion["category"] == "cooling_support"  # the suggestion differs from the record...
    assert (after["category"], after["priority"], after["status"]) == ("other", "medium", "pending")  # ...unchanged
    assert suggestion["centre_id"] is not None
    assert booking_count(app) == 0


def test_suggestion_is_listed_and_can_be_read_back(client, staff):
    request_id = heat_request(client, staff)["id"]
    created = suggest(client, staff, request_id).get_json()

    listed = client.get("/suggestions?status=pending", headers=staff).get_json()
    by_request = client.get(f"/suggestions?support_request_id={request_id}", headers=staff).get_json()
    read = client.get(f"/suggestions/{created['id']}", headers=staff).get_json()

    assert [s["id"] for s in listed] == [created["id"]]
    assert [s["id"] for s in by_request] == [created["id"]]
    assert read == created


def test_suggestion_creation_is_audited(client, staff):
    created = suggest(client, staff, heat_request(client, staff)["id"]).get_json()

    entries = client.get(f"/audit?item_type=suggestion&item_id={created['id']}", headers=staff).get_json()

    assert [(e["action"], e["actor"]) for e in entries] == [("created", "sam")]


def test_suggestion_for_unknown_request_is_404(client, staff):
    response = suggest(client, staff, 9999)

    assert response.status_code == 404
    assert response.get_json() == {"error": "Support request not found"}


def test_unknown_suggestion_is_404(client, staff):
    assert client.get("/suggestions/9999", headers=staff).status_code == 404


def test_suggestion_needs_a_valid_request_id(client, staff):
    for body in ({}, {"support_request_id": "1"}, {"support_request_id": 1, "extra": True}):
        assert client.post("/suggestions", json=body, headers=staff).status_code == 400


def test_invalid_status_filter_is_400(client, staff):
    assert client.get("/suggestions?status=maybe", headers=staff).status_code == 400


def test_suggestions_are_staff_only(client, staff, non_staff):
    request_id = new_support_request(client, staff)

    assert suggest(client, non_staff, request_id).status_code == 403
    assert client.get("/suggestions", headers=non_staff).status_code == 403
    assert client.get("/suggestions").status_code == 401
