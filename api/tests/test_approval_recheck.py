"""Tests for the capacity recheck when staff approve an allocation (US08d).

An AI suggestion (US08a) may propose a centre minutes or hours before staff approve it (US08c).
By then the centre may have filled or closed. :func:`book_approved_allocation` is the one function
US08c's approval must call to reserve the place; these tests prove it checks the centre again at
approval time and refuses exactly as ``POST /bookings`` does (US04b).

The service-level tests treat the "suggestion" as the centre and request chosen earlier. The tests at the
bottom go end to end through US08c's approve endpoint (written once US08c existed).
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


# End to end through US08c's approve endpoint


def suggest_for_old_mill(client, staff):
    """A cooling request in the East: triage suggests Old Mill Youth Club (East, 2 places) while it has space."""
    body = {"requester_name": "Test Resident", "area": "East", "description": "Flat is very hot, needs cooling"}
    request_id = client.post("/support-requests", json=body, headers=staff).get_json()["id"]
    return client.post("/suggestions", json={"support_request_id": request_id}, headers=staff).get_json()


def suggestion_audit(client, staff, suggestion_id):
    return client.get(f"/audit?item_type=suggestion&item_id={suggestion_id}", headers=staff).get_json()


@pytest.mark.parametrize(("change", "error"), [("fill", "Centre is full"), ("close", "Centre is closed")])
def test_approve_endpoint_refuses_a_centre_that_filled_or_closed_since_the_suggestion(
    app, client, staff, old_mill, change, error
):
    suggestion = suggest_for_old_mill(client, staff)
    assert suggestion["centre_id"] == old_mill
    if change == "fill":
        fill(client, staff, old_mill, 2)
    else:
        set_centre_open(app, old_mill, False)
    bookings_before = booking_count(app)
    audit_before = suggestion_audit(client, staff, suggestion["id"])

    response = client.post(f"/suggestions/{suggestion['id']}/approve", headers=staff)
    direct = book(client, staff, old_mill, new_support_request(client, staff))

    # Criteria 1 and 2: the same JSON error and status code as POST /bookings (US04b), nothing saved.
    assert (response.status_code, response.get_json()) == (409, {"error": error})
    assert (direct.status_code, direct.get_json()) == (409, {"error": error})
    assert booking_count(app) == bookings_before
    assert client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"] == "pending"
    assert suggestion_audit(client, staff, suggestion["id"]) == audit_before


def test_approve_endpoint_with_space_reserves_exactly_one_place(app, client, staff, old_mill):
    suggestion = suggest_for_old_mill(client, staff)
    fill(client, staff, old_mill, 1)
    bookings_before = booking_count(app)

    response = client.post(f"/suggestions/{suggestion['id']}/approve", headers=staff)

    # Criterion 3: one place reserved and the booking saved.
    assert response.status_code == 200
    assert response.get_json()["booking"]["centre_id"] == old_mill
    assert booking_count(app) == bookings_before + 1
    with app.app_context():
        assert active_bookings_at(old_mill) == 2
