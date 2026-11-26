"""Tests for the cooling-space booking endpoints (``/bookings``).

They cover the booking acceptance criteria of user story US04b: staff can create and update
bookings; invalid or missing input gets a JSON error with the right status code; and bookings
at full or closed centres are refused with 409 and leave the data unchanged.

The tests use the fictional seed centres loaded by ``conftest.py`` (see ``centres/seed.py``):
Riverside Community Hall (40 places), Elm Street Library (15), Old Mill Youth Club (2 places,
used for capacity tests) and Station Road Chapel (closed).
"""

import pytest
from sqlalchemy import func, select

from heatshield_api.features.bookings import Booking
from heatshield_api.features.centres import Centre
from heatshield_api.shared.db import db

# Helpers and fixtures


def booking_count(app):
    """Return how many bookings are stored, to prove a refused request saved nothing."""
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(Booking))


def set_centre_open(app, centre_id, is_open):
    """Open or close a centre directly in the database (there is no endpoint for this yet)."""
    with app.app_context():
        db.session.get(Centre, centre_id).is_open = is_open
        db.session.commit()


def centre_id(client, staff, name):
    """Look up a seed centre's id by name, so tests do not depend on insertion order."""
    return next(c["id"] for c in client.get("/centres", headers=staff).get_json() if c["name"] == name)


def book(client, staff, centre, support_request):
    """Send a create-booking request and return the raw response."""
    return client.post("/bookings", json={"centre_id": centre, "support_request_id": support_request}, headers=staff)


@pytest.fixture
def support_request_id(client, staff):
    """Create a support request to attach bookings to, and return its id."""
    body = {"requester_name": "Test Resident", "area": "North", "description": "Needs a cool place this afternoon"}
    return client.post("/support-requests", json=body, headers=staff).get_json()["id"]


@pytest.fixture
def riverside(client, staff):
    """The id of an open centre with plenty of space."""
    return centre_id(client, staff, "Riverside Community Hall")


@pytest.fixture
def old_mill(client, staff):
    """The id of an open centre with only two places, so it is quick to fill."""
    return centre_id(client, staff, "Old Mill Youth Club")


@pytest.fixture
def chapel(client, staff):
    """The id of the closed seed centre."""
    return centre_id(client, staff, "Station Road Chapel")


@pytest.fixture
def booking(client, staff, riverside, support_request_id):
    """An active booking at Riverside, as returned by the API."""
    body = {"centre_id": riverside, "support_request_id": support_request_id}
    return client.post("/bookings", json=body, headers=staff).get_json()


# Creating bookings


def test_staff_can_create_booking(client, staff, riverside, support_request_id):
    response = client.post(
        "/bookings", json={"centre_id": riverside, "support_request_id": support_request_id}, headers=staff
    )

    assert response.status_code == 201
    body = response.get_json()
    assert isinstance(body["id"], int)
    assert body["centre_id"] == riverside
    assert body["support_request_id"] == support_request_id
    assert body["status"] == "active"
    assert body["created_by"] == "sam"


def test_created_booking_is_saved_and_can_be_read_back(client, staff, booking):
    response = client.get(f"/bookings/{booking['id']}", headers=staff)

    assert response.status_code == 200
    assert response.get_json() == booking


def test_create_booking_with_missing_fields_is_400(client, staff):
    response = client.post("/bookings", json={}, headers=staff)

    assert response.status_code == 400
    assert "centre_id" in response.get_json()["error"]


@pytest.mark.parametrize("bad", ["1", 1.5, True, 0, -3, None])
def test_create_booking_with_non_positive_whole_number_id_is_400(client, staff, support_request_id, bad):
    response = client.post(
        "/bookings", json={"centre_id": bad, "support_request_id": support_request_id}, headers=staff
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "centre_id must be a positive whole number"


def test_create_booking_with_unknown_field_is_400(client, staff, riverside, support_request_id):
    body = {"centre_id": riverside, "support_request_id": support_request_id, "status": "cancelled"}

    response = client.post("/bookings", json=body, headers=staff)

    assert response.status_code == 400
    assert response.get_json()["error"] == "Unknown field: status"


def test_create_booking_without_json_object_is_400(client, staff):
    response = client.post("/bookings", data="not json", headers=staff)

    assert response.status_code == 400


def test_create_booking_at_unknown_centre_is_404(client, staff, support_request_id):
    response = client.post(
        "/bookings", json={"centre_id": 9999, "support_request_id": support_request_id}, headers=staff
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Centre not found"


def test_create_booking_for_unknown_support_request_is_404(client, staff, riverside):
    response = client.post("/bookings", json={"centre_id": riverside, "support_request_id": 9999}, headers=staff)

    assert response.status_code == 404
    assert response.get_json()["error"] == "Support request not found"


# Reading bookings


def test_unknown_booking_is_404(client, staff):
    response = client.get("/bookings/9999", headers=staff)

    assert response.status_code == 404
    assert response.get_json()["error"] == "Booking not found"


# Updating bookings


def test_staff_can_move_booking_to_another_centre(client, staff, booking):
    elm_street = centre_id(client, staff, "Elm Street Library")

    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": elm_street}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["centre_id"] == elm_street
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["centre_id"] == elm_street


def test_staff_can_cancel_booking(client, staff, booking):
    response = client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["status"] == "cancelled"
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["status"] == "cancelled"


def test_update_unknown_booking_is_404(client, staff):
    response = client.patch("/bookings/9999", json={"status": "cancelled"}, headers=staff)

    assert response.status_code == 404
    assert response.get_json()["error"] == "Booking not found"


def test_move_booking_to_unknown_centre_is_404_and_booking_unchanged(client, staff, booking):
    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": 9999}, headers=staff)

    assert response.status_code == 404
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json() == booking


@pytest.mark.parametrize(
    ("body", "error"),
    [
        ({}, "A non-empty JSON object is required"),
        ({"status": "pending"}, "status must be one of: active, cancelled"),
        ({"support_request_id": 1}, "Unknown field: support_request_id"),
        ({"centre_id": "2"}, "centre_id must be a positive whole number"),
    ],
)
def test_invalid_booking_update_is_400_and_booking_unchanged(client, staff, booking, body, error):
    response = client.patch(f"/bookings/{booking['id']}", json=body, headers=staff)

    assert response.status_code == 400
    assert response.get_json()["error"] == error
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json() == booking


# Access control (the full permission rules are tested separately)


def test_non_staff_cannot_create_or_update_bookings(client, non_staff, staff, booking, riverside, support_request_id):
    body = {"centre_id": riverside, "support_request_id": support_request_id}

    assert client.post("/bookings", json=body, headers=non_staff).status_code == 403
    assert (
        client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=non_staff).status_code == 403
    )
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["status"] == "active"


def test_booking_endpoints_need_authentication(client, booking):
    assert client.post("/bookings", json={}).status_code == 401
    assert client.get(f"/bookings/{booking['id']}").status_code == 401


# Full and closed centres


def test_booking_at_full_centre_is_409_and_not_saved(app, client, staff, old_mill, support_request_id):
    assert book(client, staff, old_mill, support_request_id).status_code == 201
    assert book(client, staff, old_mill, support_request_id).status_code == 201
    before = booking_count(app)

    response = book(client, staff, old_mill, support_request_id)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is full"}
    assert booking_count(app) == before


def test_booking_at_closed_centre_is_409_and_not_saved(app, client, staff, chapel, support_request_id):
    response = book(client, staff, chapel, support_request_id)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is closed"}
    assert booking_count(app) == 0


def test_cancelled_booking_frees_its_place(client, staff, old_mill, support_request_id):
    first = book(client, staff, old_mill, support_request_id).get_json()
    book(client, staff, old_mill, support_request_id)
    client.patch(f"/bookings/{first['id']}", json={"status": "cancelled"}, headers=staff)

    assert book(client, staff, old_mill, support_request_id).status_code == 201


def test_move_booking_to_full_centre_is_409_and_booking_unchanged(client, staff, booking, old_mill, support_request_id):
    book(client, staff, old_mill, support_request_id)
    book(client, staff, old_mill, support_request_id)

    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=staff)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is full"}
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json() == booking


def test_move_booking_to_closed_centre_is_409_and_booking_unchanged(client, staff, booking, chapel):
    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": chapel}, headers=staff)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is closed"}
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json() == booking


def test_booking_does_not_count_against_its_own_centre(client, staff, old_mill, support_request_id):
    first = book(client, staff, old_mill, support_request_id).get_json()
    book(client, staff, old_mill, support_request_id)

    response = client.patch(f"/bookings/{first['id']}", json={"centre_id": old_mill, "status": "active"}, headers=staff)

    assert response.status_code == 200


def test_reactivating_booking_at_full_centre_is_409(client, staff, old_mill, support_request_id):
    first = book(client, staff, old_mill, support_request_id).get_json()
    book(client, staff, old_mill, support_request_id)
    client.patch(f"/bookings/{first['id']}", json={"status": "cancelled"}, headers=staff)
    book(client, staff, old_mill, support_request_id)

    response = client.patch(f"/bookings/{first['id']}", json={"status": "active"}, headers=staff)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is full"}
    assert client.get(f"/bookings/{first['id']}", headers=staff).get_json()["status"] == "cancelled"


def test_reactivating_booking_at_centre_that_has_closed_is_409(app, client, staff, booking, riverside):
    client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)
    set_centre_open(app, riverside, False)

    response = client.patch(f"/bookings/{booking['id']}", json={"status": "active"}, headers=staff)

    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is closed"}


def test_booking_at_centre_that_has_closed_can_still_be_cancelled(app, client, staff, booking, riverside):
    set_centre_open(app, riverside, False)

    response = client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["status"] == "cancelled"


# Review follow-ups: access to reads and updates, and ids too large for the database


def test_non_staff_cannot_read_a_booking(client, non_staff, booking):
    response = client.get(f"/bookings/{booking['id']}", headers=non_staff)

    assert response.status_code == 403
    assert response.get_json() == {"error": "staff role required"}


def test_unauthenticated_user_cannot_update_a_booking(client, staff, booking):
    response = client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"})

    assert response.status_code == 401
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["status"] == "active"


#: One past the largest id SQLite can store (a signed 64-bit integer).
TOO_LARGE = 2**63


@pytest.mark.parametrize("field", ["centre_id", "support_request_id"])
@pytest.mark.parametrize("huge", [TOO_LARGE, 10**30])
def test_create_booking_with_id_too_large_for_database_is_400(
    app, client, staff, riverside, support_request_id, field, huge
):
    body = {"centre_id": riverside, "support_request_id": support_request_id, field: huge}

    response = client.post("/bookings", json=body, headers=staff)

    assert response.status_code == 400
    assert response.get_json() == {"error": f"{field} must be a positive whole number"}
    assert booking_count(app) == 0


def test_move_booking_to_id_too_large_for_database_is_400(client, staff, booking):
    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": TOO_LARGE}, headers=staff)

    assert response.status_code == 400
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json() == booking


@pytest.mark.parametrize("method", ["get", "patch"])
def test_booking_url_with_id_too_large_for_database_is_404(client, staff, method):
    response = getattr(client, method)(f"/bookings/{TOO_LARGE}", json={"status": "cancelled"}, headers=staff)

    assert response.status_code == 404
    assert response.get_json() == {"error": "Booking not found"}
