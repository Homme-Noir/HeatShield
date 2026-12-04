"""Tests for the cooling-centre closure change request (Sprint 2).

Change request from the Product Owner: a cooling centre can close at short notice. Staff must be
able to mark it closed, see which bookings it affects, and move those people elsewhere.

Agreed API shape (with the UI developer):
- PATCH /centres/<id> with {"is_open": false|true}: staff only, recorded in the audit trail.
- Closing moves the centre's active bookings to "needs_reassignment"; they stop taking a place.
- GET /bookings?centre_id=<id>&status=needs_reassignment lists them.
- PATCH /bookings/<id> with {"centre_id": X} on a flagged booking makes it active again, with
  the usual closed/full checks.
- Reopening does not change flagged bookings back. Cancelling a flagged booking is allowed.

Seed centres: Riverside (40 places), Old Mill (2 places), Station Road Chapel (closed).
"""

import pytest
from booking_helpers import book, new_support_request
from flask_migrate import downgrade, upgrade
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from heatshield_api import Settings, create_app
from heatshield_api.features.bookings import Booking
from heatshield_api.shared.db import db

TOKEN = "test-service-token"
BEFORE_CLOSURE = "41807dfdfe56"  # the migration before this change request


def close(client, staff, centre, is_open=False):
    return client.patch(f"/centres/{centre}", json={"is_open": is_open}, headers=staff)


def booking_status(client, staff, booking_id):
    return client.get(f"/bookings/{booking_id}", headers=staff).get_json()["status"]


def audit_for(client, staff, item_type, item_id):
    return client.get(f"/audit?item_type={item_type}&item_id={item_id}", headers=staff).get_json()


@pytest.fixture
def two_bookings_at_riverside(client, staff, riverside):
    """Two active bookings at Riverside, for two different support requests."""
    ids = []
    for _ in range(2):
        request_id = new_support_request(client, staff)
        ids.append(book(client, staff, riverside, request_id).get_json()["id"])
    return ids


# Closing and reopening a centre


def test_staff_can_close_a_centre(client, staff, riverside):
    response = close(client, staff, riverside)

    assert response.status_code == 200
    assert response.get_json()["is_open"] is False
    listed = next(c for c in client.get("/centres", headers=staff).get_json() if c["id"] == riverside)
    assert listed["is_open"] is False


def test_staff_can_reopen_a_centre(client, staff, chapel):
    response = close(client, staff, chapel, is_open=True)

    assert response.status_code == 200
    assert response.get_json()["is_open"] is True


def test_non_staff_cannot_close_a_centre(client, non_staff, staff, riverside):
    response = close(client, non_staff, riverside)

    assert response.status_code == 403
    listed = next(c for c in client.get("/centres", headers=staff).get_json() if c["id"] == riverside)
    assert listed["is_open"] is True


def test_closing_without_sign_in_is_401(client, riverside):
    assert client.patch(f"/centres/{riverside}", json={"is_open": False}).status_code == 401


def test_closing_an_unknown_centre_is_404(client, staff):
    assert close(client, staff, 9999).status_code == 404


@pytest.mark.parametrize("body", [{}, {"is_open": "false"}, {"is_open": 0}, {"is_open": None}])
def test_is_open_must_be_true_or_false(client, staff, riverside, body):
    response = client.patch(f"/centres/{riverside}", json=body, headers=staff)

    assert response.status_code == 400
    assert "is_open" in response.get_json()["error"]


def test_closing_rejects_unknown_fields(client, staff, riverside):
    response = client.patch(f"/centres/{riverside}", json={"is_open": False, "capacity": 0}, headers=staff)

    assert response.status_code == 400
    assert response.get_json()["error"] == "Unknown field: capacity"


def test_closing_is_recorded_in_audit_trail_with_who_and_when(client, staff, riverside):
    close(client, staff, riverside)

    entries = audit_for(client, staff, "centre", riverside)
    assert len(entries) == 1
    assert entries[0]["actor"] == "sam"
    assert entries[0]["action"] == "closed"
    assert entries[0]["old_value"] == {"is_open": True}
    assert entries[0]["new_value"] == {"is_open": False}
    assert entries[0]["created_at"]


def test_reopening_is_recorded_as_reopened(client, staff, chapel):
    close(client, staff, chapel, is_open=True)

    assert [e["action"] for e in audit_for(client, staff, "centre", chapel)] == ["reopened"]


def test_closing_an_already_closed_centre_is_409_and_changes_nothing(client, staff, chapel):
    """Decision D9: a repeat close is refused, so the screen can say "already closed"."""
    response = close(client, staff, chapel)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is already closed"}
    assert audit_for(client, staff, "centre", chapel) == []


def test_reopening_an_open_centre_is_409_and_changes_nothing(client, staff, riverside):
    response = close(client, staff, riverside, is_open=True)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is already open"}
    assert audit_for(client, staff, "centre", riverside) == []


# What closing does to bookings


def test_closing_flags_active_bookings_for_reassignment(client, staff, riverside, two_bookings_at_riverside):
    close(client, staff, riverside)

    assert [booking_status(client, staff, b) for b in two_bookings_at_riverside] == ["needs_reassignment"] * 2


def test_closing_leaves_cancelled_bookings_alone(client, staff, riverside, two_bookings_at_riverside):
    cancelled = two_bookings_at_riverside[0]
    client.patch(f"/bookings/{cancelled}", json={"status": "cancelled"}, headers=staff)

    close(client, staff, riverside)

    assert booking_status(client, staff, cancelled) == "cancelled"


def test_closing_does_not_touch_other_centres(client, staff, riverside, old_mill):
    other = book(client, staff, old_mill, new_support_request(client, staff)).get_json()["id"]

    close(client, staff, riverside)

    assert booking_status(client, staff, other) == "active"


def test_each_flagged_booking_gets_an_audit_entry(client, staff, riverside, two_bookings_at_riverside):
    close(client, staff, riverside)

    for booking_id in two_bookings_at_riverside:
        entries = audit_for(client, staff, "booking", booking_id)
        assert entries[-1]["action"] == "flagged_for_reassignment"
        assert entries[-1]["old_value"]["status"] == "active"
        assert entries[-1]["new_value"]["status"] == "needs_reassignment"


def test_flagged_bookings_stop_taking_a_place(client, staff, app, old_mill):
    """Old Mill has 2 places. After closing and reopening, both places are free again."""
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))
    close(client, staff, old_mill)
    close(client, staff, old_mill, is_open=True)

    assert book(client, staff, old_mill, new_support_request(client, staff)).status_code == 201


def test_closed_centre_refuses_new_bookings(client, staff, riverside, support_request_id):
    close(client, staff, riverside)

    response = book(client, staff, riverside, support_request_id)

    assert response.status_code == 409
    assert response.get_json()["error"] == "Centre is closed"


def test_reopening_does_not_reactivate_flagged_bookings(client, staff, riverside, two_bookings_at_riverside):
    close(client, staff, riverside)
    close(client, staff, riverside, is_open=True)

    assert [booking_status(client, staff, b) for b in two_bookings_at_riverside] == ["needs_reassignment"] * 2


def test_a_refused_close_changes_no_bookings(client, non_staff, staff, riverside, two_bookings_at_riverside):
    close(client, non_staff, riverside)

    assert [booking_status(client, staff, b) for b in two_bookings_at_riverside] == ["active"] * 2


# Listing bookings


def test_list_flagged_bookings_for_a_centre(client, staff, riverside, old_mill, two_bookings_at_riverside):
    book(client, staff, old_mill, new_support_request(client, staff))
    close(client, staff, riverside)

    response = client.get(f"/bookings?centre_id={riverside}&status=needs_reassignment", headers=staff)

    assert response.status_code == 200
    assert [b["id"] for b in response.get_json()] == two_bookings_at_riverside


def test_list_bookings_without_filters_returns_all(client, staff, two_bookings_at_riverside):
    response = client.get("/bookings", headers=staff)

    assert [b["id"] for b in response.get_json()] == two_bookings_at_riverside


def test_list_bookings_needs_staff(client, non_staff):
    assert client.get("/bookings", headers=non_staff).status_code == 403


BAD_FILTERS = [
    "status=lost",
    "centre_id=abc",
    "centre_id=0",
    "centre_id=-1",
    f"centre_id={2**63}",
    "support_request_id=abc",
    "support_request_id=0",
    "colour=red",
]


@pytest.mark.parametrize("query", BAD_FILTERS)
def test_list_bookings_rejects_bad_filters(client, staff, query):
    assert client.get(f"/bookings?{query}", headers=staff).status_code == 400


def test_list_bookings_for_one_support_request(client, staff, riverside, two_bookings_at_riverside):
    first = two_bookings_at_riverside[0]
    request_id = client.get(f"/bookings/{first}", headers=staff).get_json()["support_request_id"]

    response = client.get(f"/bookings?support_request_id={request_id}", headers=staff)

    assert response.status_code == 200
    assert [b["id"] for b in response.get_json()] == [first]


# Reassigning a flagged booking


@pytest.fixture
def flagged(client, staff, riverside, support_request_id):
    """A booking at Riverside that was flagged when Riverside closed."""
    booking_id = book(client, staff, riverside, support_request_id).get_json()["id"]
    close(client, staff, riverside)
    return booking_id


def test_moving_a_flagged_booking_makes_it_active(client, staff, flagged, old_mill):
    response = client.patch(f"/bookings/{flagged}", json={"centre_id": old_mill}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["centre_id"] == old_mill
    assert response.get_json()["status"] == "active"
    assert audit_for(client, staff, "booking", flagged)[-1]["action"] == "reassigned"


def test_moving_a_flagged_booking_to_a_closed_centre_is_409(client, staff, flagged, chapel):
    response = client.patch(f"/bookings/{flagged}", json={"centre_id": chapel}, headers=staff)

    assert response.status_code == 409
    assert booking_status(client, staff, flagged) == "needs_reassignment"


def test_moving_a_flagged_booking_to_a_full_centre_is_409(client, staff, flagged, old_mill):
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))

    response = client.patch(f"/bookings/{flagged}", json={"centre_id": old_mill}, headers=staff)

    assert response.status_code == 409
    assert response.get_json()["error"] == "Centre is full"
    assert booking_status(client, staff, flagged) == "needs_reassignment"


def test_flagged_booking_can_be_cancelled(client, staff, flagged):
    response = client.patch(f"/bookings/{flagged}", json={"status": "cancelled"}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["status"] == "cancelled"


def test_staff_cannot_set_needs_reassignment_by_hand(client, staff, riverside, support_request_id):
    booking_id = book(client, staff, riverside, support_request_id).get_json()["id"]

    response = client.patch(f"/bookings/{booking_id}", json={"status": "needs_reassignment"}, headers=staff)

    assert response.status_code == 400
    assert booking_status(client, staff, booking_id) == "active"


def test_database_accepts_needs_reassignment_status(app, staff, client, riverside, support_request_id):
    """The migration widened the status check constraint (needs_reassignment would fail without it)."""
    booking_id = book(client, staff, riverside, support_request_id).get_json()["id"]
    with app.app_context():
        db.session.get(Booking, booking_id).status = "needs_reassignment"
        db.session.commit()
        assert db.session.get(Booking, booking_id).status == "needs_reassignment"


def test_database_still_refuses_made_up_statuses(app, staff, client, riverside, support_request_id):
    booking_id = book(client, staff, riverside, support_request_id).get_json()["id"]
    with app.app_context(), pytest.raises(IntegrityError):
        db.session.get(Booking, booking_id).status = "lost"
        db.session.commit()


def test_closure_migration_runs_down_and_up_with_flagged_data(tmp_path):
    """Downgrading must turn rows the old constraints forbid into allowed ones, then upgrade again cleanly."""
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'm.sqlite3'}", service_token=TOKEN, testing=True)
    app = create_app(settings)
    with app.app_context():
        upgrade()
        db.session.execute(text("INSERT INTO centres (name, area, capacity, is_open) VALUES ('Hall', 'North', 5, 0)"))
        db.session.execute(
            text(
                "INSERT INTO support_requests (requester_name, area, description, status, category, priority, "
                "emergency_flag, emergency_terms) VALUES ('A', 'North', 'x', 'pending', 'other', 'low', 0, '[]')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO bookings (centre_id, support_request_id, status, created_by) "
                "VALUES (1, 1, 'needs_reassignment', 'sam')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO audit_entries (actor, item_type, item_id, action, created_at) "
                "VALUES ('sam', 'centre', 1, 'closed', '2026-12-03 10:00:00')"
            )
        )
        db.session.commit()

        downgrade(revision=BEFORE_CLOSURE)
        assert db.session.execute(text("SELECT status FROM bookings")).scalar() == "cancelled"
        assert db.session.execute(text("SELECT count(*) FROM audit_entries WHERE item_type = 'centre'")).scalar() == 0

        upgrade()
        db.session.execute(text("UPDATE bookings SET status = 'needs_reassignment'"))
        db.session.commit()
        assert db.session.execute(text("SELECT status FROM bookings")).scalar() == "needs_reassignment"
        assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1
