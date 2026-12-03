"""Tests for the audit trail (US06b).

Criteria: every booking create, change, cancel or reassign, and every request status change,
stores who did it, the item, the old and new values and a timestamp; the trail for a request or
booking lists changes in time order with their actor; refused changes add nothing.

The staff fixture acts as "sam" (see conftest.py).
"""

from datetime import datetime

import pytest
from booking_helpers import book, new_support_request


def trail(client, staff, item_type, item_id):
    response = client.get(f"/audit?item_type={item_type}&item_id={item_id}", headers=staff)
    assert response.status_code == 200
    return response.get_json()


def all_entries_count(app):
    from sqlalchemy import func, select

    from heatshield_api.features.audit import AuditEntry
    from heatshield_api.shared.db import db

    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(AuditEntry))


# Criterion 1: bookings


def test_creating_a_booking_is_audited(client, staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()

    [entry] = trail(client, staff, "booking", booking["id"])

    assert entry["actor"] == "sam"
    assert entry["item_type"] == "booking"
    assert entry["item_id"] == booking["id"]
    assert entry["action"] == "created"
    assert entry["old_value"] is None
    assert entry["new_value"] == {"centre_id": riverside, "status": "active"}
    assert datetime.fromisoformat(entry["created_at"]).tzinfo is not None


def test_cancelling_a_booking_is_audited_with_old_and_new_status(client, staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)

    entry = trail(client, staff, "booking", booking["id"])[-1]

    assert entry["action"] == "cancelled"
    assert entry["old_value"] == {"centre_id": riverside, "status": "active"}
    assert entry["new_value"] == {"centre_id": riverside, "status": "cancelled"}


def test_reassigning_a_booking_is_audited(client, staff, riverside, old_mill, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=staff)

    entry = trail(client, staff, "booking", booking["id"])[-1]

    assert entry["action"] == "reassigned"
    assert entry["old_value"]["centre_id"] == riverside
    assert entry["new_value"]["centre_id"] == old_mill


def test_reactivating_a_booking_is_audited(client, staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)
    client.patch(f"/bookings/{booking['id']}", json={"status": "active"}, headers=staff)

    assert trail(client, staff, "booking", booking["id"])[-1]["action"] == "reactivated"


def test_an_update_that_changes_nothing_adds_no_entry(client, staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"status": "active"}, headers=staff)

    assert len(trail(client, staff, "booking", booking["id"])) == 1


# Criterion 1: request status


def test_changing_a_request_status_is_audited(client, staff):
    request_id = new_support_request(client, staff)
    client.patch(f"/support-requests/{request_id}", json={"status": "completed"}, headers=staff)

    [entry] = trail(client, staff, "support_request", request_id)

    assert entry["actor"] == "sam"
    assert entry["action"] == "status_changed"
    assert entry["old_value"] == {"status": "pending"}
    assert entry["new_value"] == {"status": "completed"}


def test_status_entry_records_the_real_old_value(client, staff):
    request_id = new_support_request(client, staff, "in_progress")
    client.patch(f"/support-requests/{request_id}", json={"status": "completed"}, headers=staff)

    entry = trail(client, staff, "support_request", request_id)[-1]

    assert entry["old_value"] == {"status": "in_progress"}
    assert entry["new_value"] == {"status": "completed"}


def test_editing_other_request_fields_adds_no_status_entry(client, staff):
    request_id = new_support_request(client, staff)
    client.patch(f"/support-requests/{request_id}", json={"description": "Now needs water too"}, headers=staff)

    assert trail(client, staff, "support_request", request_id) == []


# Criterion 2: the trail lists changes in time order with their actor


def test_trail_lists_changes_in_time_order_with_actor(client, staff, riverside, old_mill, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    other_staff = {**staff, "HeatShield-Actor": "priya"}
    client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=other_staff)
    client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)

    entries = trail(client, staff, "booking", booking["id"])

    assert [(e["action"], e["actor"]) for e in entries] == [
        ("created", "sam"),
        ("reassigned", "priya"),
        ("cancelled", "sam"),
    ]
    assert [e["created_at"] for e in entries] == sorted(e["created_at"] for e in entries)


def test_trail_only_shows_the_requested_item(client, staff, riverside):
    first = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    book(client, staff, riverside, new_support_request(client, staff))

    assert [e["item_id"] for e in trail(client, staff, "booking", first["id"])] == [first["id"]]


# Criterion 3: refused changes add no entry


def test_refused_booking_at_full_centre_adds_no_entry(app, client, staff, old_mill):
    book(client, staff, old_mill, new_support_request(client, staff))
    book(client, staff, old_mill, new_support_request(client, staff))
    before = all_entries_count(app)

    assert book(client, staff, old_mill, new_support_request(client, staff)).status_code == 409
    assert all_entries_count(app) == before


def test_refused_move_to_closed_centre_adds_no_entry(client, staff, riverside, chapel, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()

    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": chapel}, headers=staff)

    assert response.status_code == 409
    assert len(trail(client, staff, "booking", booking["id"])) == 1


def test_change_refused_for_non_staff_adds_no_entry(app, client, staff, non_staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    before = all_entries_count(app)

    assert (
        client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=non_staff).status_code == 403
    )
    response = client.patch(f"/support-requests/{support_request_id}", json={"status": "completed"}, headers=non_staff)
    assert response.status_code == 403
    assert all_entries_count(app) == before


def test_invalid_status_change_adds_no_entry(client, staff, support_request_id):
    response = client.patch(f"/support-requests/{support_request_id}", json={"status": "done"}, headers=staff)

    assert response.status_code == 400
    assert trail(client, staff, "support_request", support_request_id) == []


# Reading the trail


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?item_type=booking",
        "?item_id=1",
        "?item_type=volunteer&item_id=1",
        "?item_type=booking&item_id=0",
        "?item_type=booking&item_id=x",
    ],
)
def test_trail_needs_a_valid_item_type_and_id(client, staff, query):
    assert client.get(f"/audit{query}", headers=staff).status_code == 400


def test_trail_is_staff_only(client, non_staff):
    assert client.get("/audit?item_type=booking&item_id=1", headers=non_staff).status_code == 403
    assert client.get("/audit?item_type=booking&item_id=1").status_code == 401


def test_moving_and_changing_status_at_once_is_audited_as_updated(client, staff, riverside, old_mill):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)

    client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill, "status": "active"}, headers=staff)

    entry = trail(client, staff, "booking", booking["id"])[-1]
    assert entry["action"] == "updated"
    assert entry["old_value"] == {"centre_id": riverside, "status": "cancelled"}
    assert entry["new_value"] == {"centre_id": old_mill, "status": "active"}


def test_recording_an_unknown_item_type_is_a_programming_error(app):
    from heatshield_api.features.audit import record

    with app.app_context(), pytest.raises(ValueError, match="Unknown audit item type"):
        record(actor="sam", item_type="volunteer", item_id=1, action="created")
