"""Tests for what a booking does to its support request and to availability (US07c, criterion 1).

Given an open request and a cooling space with places left, when staff create a booking, then it
is saved, the centre's remaining places drop by one and the request's status updates.

Team decision assumed here: booking a ``pending`` request moves it to ``in_progress``. A request
that is already ``in_progress`` stays as it is.
"""

from booking_helpers import book, new_support_request


def request_status(client, staff, request_id):
    return client.get(f"/support-requests/{request_id}", headers=staff).get_json()["status"]


def request_trail(client, staff, request_id):
    return client.get(f"/audit?item_type=support_request&item_id={request_id}", headers=staff).get_json()


def remaining_at(client, staff, name):
    rows = client.get("/availability", headers=staff).get_json()
    return next(row["remaining"] for row in rows if row["name"] == name)


def test_booking_a_pending_request_moves_it_to_in_progress(client, staff, riverside):
    request_id = new_support_request(client, staff)

    assert book(client, staff, riverside, request_id).status_code == 201
    assert request_status(client, staff, request_id) == "in_progress"


def test_booking_an_in_progress_request_leaves_it_in_progress(client, staff, riverside):
    request_id = new_support_request(client, staff, "in_progress")

    assert book(client, staff, riverside, request_id).status_code == 201
    assert request_status(client, staff, request_id) == "in_progress"


def test_booking_reduces_remaining_places_by_one(client, staff, riverside):
    before = remaining_at(client, staff, "Riverside Community Hall")

    book(client, staff, riverside, new_support_request(client, staff))

    assert remaining_at(client, staff, "Riverside Community Hall") == before - 1


def test_refused_booking_at_full_centre_leaves_request_pending(client, staff, old_mill):
    book(client, staff, old_mill, new_support_request(client, staff))
    book(client, staff, old_mill, new_support_request(client, staff))
    request_id = new_support_request(client, staff)

    assert book(client, staff, old_mill, request_id).status_code == 409
    assert request_status(client, staff, request_id) == "pending"


def test_refused_booking_at_closed_centre_leaves_request_pending(client, staff, chapel):
    request_id = new_support_request(client, staff)

    assert book(client, staff, chapel, request_id).status_code == 409
    assert request_status(client, staff, request_id) == "pending"


def test_status_change_from_booking_is_in_the_audit_trail(client, staff, riverside):
    """US06b records every request status change, including the one a booking makes."""
    request_id = new_support_request(client, staff)

    book(client, staff, riverside, request_id)

    [entry] = request_trail(client, staff, request_id)
    assert entry["action"] == "status_changed"
    assert entry["actor"] == "sam"
    assert entry["old_value"] == {"status": "pending"}
    assert entry["new_value"] == {"status": "in_progress"}


def test_booking_an_in_progress_request_adds_no_status_entry(client, staff, riverside):
    request_id = new_support_request(client, staff, "in_progress")
    entries_before = len(request_trail(client, staff, request_id))

    book(client, staff, riverside, request_id)

    assert len(request_trail(client, staff, request_id)) == entries_before


def test_refused_booking_adds_no_status_entry(client, staff, chapel):
    request_id = new_support_request(client, staff)

    assert book(client, staff, chapel, request_id).status_code == 409
    assert request_trail(client, staff, request_id) == []
