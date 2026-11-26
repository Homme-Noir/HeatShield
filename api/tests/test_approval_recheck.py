"""Tests for the capacity recheck when staff approve an allocation (US08d).

An AI suggestion (US08a) may propose a centre minutes or hours before staff approve it (US08c).
By then the centre may have filled or closed. :func:`book_approved_allocation` is the one function
US08c's approval must call to reserve the place; these tests prove it checks the centre again at
approval time and refuses exactly as ``POST /bookings`` does (US04b).

The "suggestion" here is simply the centre and request chosen earlier: the suggestions slice does not
exist yet. The end-to-end tests through the approve endpoint are in the skipped section at the bottom.
"""

import pytest
from sqlalchemy import func, select

from heatshield_api.features.bookings import Booking, active_bookings_at, book_approved_allocation
from heatshield_api.features.centres import Centre
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import ConflictError

# Helpers. This branch was made before US07b moved the booking helpers into booking_helpers.py and
# conftest.py, so they are repeated here. Once US07b is merged, swap these for the shared ones.


def new_support_request(client, staff):
    body = {"requester_name": "Test Resident", "area": "North", "description": "Needs a cool place this afternoon"}
    return client.post("/support-requests", json=body, headers=staff).get_json()["id"]


def centre_id(client, staff, name):
    return next(c["id"] for c in client.get("/centres", headers=staff).get_json() if c["name"] == name)


def book(client, staff, centre, support_request):
    return client.post("/bookings", json={"centre_id": centre, "support_request_id": support_request}, headers=staff)


def booking_count(app):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(Booking))


def set_centre_open(app, centre, is_open):
    with app.app_context():
        db.session.get(Centre, centre).is_open = is_open
        db.session.commit()


@pytest.fixture
def riverside(client, staff):
    return centre_id(client, staff, "Riverside Community Hall")


@pytest.fixture
def old_mill(client, staff):
    return centre_id(client, staff, "Old Mill Youth Club")


def approve(app, centre, request_id, approved_by="sam"):
    """Approve an allocation of ``request_id`` to ``centre`` as if from US08c; return the booking id."""
    with app.app_context():
        booking = book_approved_allocation(centre_id=centre, support_request_id=request_id, approved_by=approved_by)
        return booking.id


def fill(client, staff, centre, places):
    """Take ``places`` places at a centre with ordinary bookings, as other staff might."""
    for _ in range(places):
        assert book(client, staff, centre, new_support_request(client, staff)).status_code == 201


# Criterion 1: the centre filled after the suggestion was made


def test_approval_is_refused_if_centre_filled_after_the_suggestion(app, client, staff, old_mill):
    suggested_request = new_support_request(client, staff)  # suggestion made while Old Mill had 2 places
    fill(client, staff, old_mill, 2)  # meanwhile other staff take both places
    before = booking_count(app)

    with pytest.raises(ConflictError, match=r"^Centre is full$"):
        approve(app, old_mill, suggested_request)

    assert booking_count(app) == before


def test_refusal_on_approval_matches_post_bookings(app, client, staff, old_mill):
    """Same message as US04b's endpoint, so the shared handler gives the same 409 JSON."""
    fill(client, staff, old_mill, 2)
    api_response = book(client, staff, old_mill, new_support_request(client, staff))

    with pytest.raises(ConflictError) as refused:
        approve(app, old_mill, new_support_request(client, staff))

    assert api_response.status_code == 409
    assert api_response.get_json() == {"error": str(refused.value)}


# Criterion 2: the centre is closed


def test_approval_is_refused_if_centre_closed_after_the_suggestion(app, client, staff, riverside):
    suggested_request = new_support_request(client, staff)
    set_centre_open(app, riverside, False)

    with pytest.raises(ConflictError, match=r"^Centre is closed$"):
        approve(app, riverside, suggested_request)

    assert booking_count(app) == 0


# Criterion 3: the centre has space


def test_approval_with_space_reserves_one_place_and_saves_the_booking(app, client, staff, old_mill):
    fill(client, staff, old_mill, 1)
    request_id = new_support_request(client, staff)

    booking_id = approve(app, old_mill, request_id, approved_by="priya")

    with app.app_context():
        saved = db.session.get(Booking, booking_id)
        assert saved.status == "active"
        assert saved.support_request_id == request_id
        assert saved.created_by == "priya"
        assert active_bookings_at(old_mill) == 2


def test_approval_cannot_reserve_more_than_the_last_place(app, client, staff, old_mill):
    fill(client, staff, old_mill, 1)
    approve(app, old_mill, new_support_request(client, staff))

    with pytest.raises(ConflictError, match=r"^Centre is full$"):
        approve(app, old_mill, new_support_request(client, staff))


# End to end through US08c's approve endpoint (Stephen's half, once US08c exists)


@pytest.mark.skip(reason="US08d: Stephen's half. Needs US08c's approve endpoint; see the docstring.")
def test_approve_endpoint_refuses_full_or_closed_centre_with_409():
    """Suggested shape:

    1. Create a request and a pending suggestion that allocates it to Old Mill (US08a/US08c).
    2. Fill Old Mill with two ordinary bookings, or close it with ``set_centre_open``.
    3. POST the approval (US08c's route) -> 409, {"error": "Centre is full"} or "Centre is closed".
    4. Check no booking was saved, the suggestion is still pending and the audit trail is unchanged.
    5. Repeat with space left -> approval succeeds and exactly one booking is saved.
    """
