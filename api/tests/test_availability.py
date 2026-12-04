"""Tests for the cooling-space availability endpoint (``GET /availability``).

They cover the API side of user story US07b, acceptance criteria 1 and 2: each centre shows its
capacity, booked places, remaining places and open or closed status, and a full or closed centre
is marked as not bookable.

Seed centres (see ``centres/seed.py``): Riverside Community Hall (40 places), Elm Street Library
(15), Hillview Leisure Centre (60), Old Mill Youth Club (2, used to fill a centre quickly) and
Station Road Chapel (25, closed).
"""

from booking_helpers import book, new_support_request

from heatshield_api.features.centres import Centre
from heatshield_api.shared.db import db

ROW_FIELDS = {"id", "name", "area", "capacity", "is_open", "booked", "remaining", "can_book"}


def availability(client, staff):
    """Return the availability rows as a list of dictionaries."""
    response = client.get("/availability", headers=staff)
    assert response.status_code == 200
    return response.get_json()


def row_for(client, staff, name):
    """Return the availability row for one seed centre, found by name."""
    return next(row for row in availability(client, staff) if row["name"] == name)


def book_new(client, staff, centre):
    """Book a place at a centre for a fresh support request and return the response."""
    return book(client, staff, centre, new_support_request(client, staff))


# AC1: every centre shows capacity, booked, remaining and open or closed


def test_availability_lists_every_seed_centre_with_all_fields(client, staff):
    rows = availability(client, staff)

    assert len(rows) == 5
    for row in rows:
        assert set(row) == ROW_FIELDS


def test_availability_is_sorted_by_centre_name(client, staff):
    names = [row["name"] for row in availability(client, staff)]

    assert names == sorted(names)


def test_centre_with_no_bookings_has_remaining_equal_to_capacity(client, staff):
    row = row_for(client, staff, "Riverside Community Hall")

    assert row["capacity"] == 40
    assert row["booked"] == 0
    assert row["remaining"] == 40
    assert row["is_open"] is True
    assert row["can_book"] is True


def test_active_bookings_reduce_remaining_places(client, staff, riverside):
    book_new(client, staff, riverside)
    book_new(client, staff, riverside)
    book_new(client, staff, riverside)

    row = row_for(client, staff, "Riverside Community Hall")

    assert row["booked"] == 3
    assert row["remaining"] == 37


def test_cancelled_bookings_do_not_take_a_place(client, staff, riverside):
    kept = book_new(client, staff, riverside).get_json()
    cancelled = book_new(client, staff, riverside).get_json()
    client.patch(f"/bookings/{cancelled['id']}", json={"status": "cancelled"}, headers=staff)

    row = row_for(client, staff, "Riverside Community Hall")

    assert kept["status"] == "active"
    assert row["booked"] == 1
    assert row["remaining"] == 39


def test_bookings_at_one_centre_do_not_change_another(client, staff, riverside):
    book_new(client, staff, riverside)

    row = row_for(client, staff, "Elm Street Library")

    assert row["booked"] == 0
    assert row["remaining"] == 15


def test_moving_a_booking_updates_both_centres(client, staff, riverside, old_mill):
    booking = book_new(client, staff, riverside).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=staff)

    assert row_for(client, staff, "Riverside Community Hall")["booked"] == 0
    assert row_for(client, staff, "Old Mill Youth Club")["booked"] == 1


# AC2: a full or closed centre is clearly marked and cannot be chosen


def test_full_centre_has_no_remaining_places_and_cannot_be_booked(client, staff, old_mill):
    book_new(client, staff, old_mill)
    book_new(client, staff, old_mill)

    row = row_for(client, staff, "Old Mill Youth Club")

    assert row["booked"] == 2
    assert row["remaining"] == 0
    assert row["is_open"] is True
    assert row["can_book"] is False


def test_closed_centre_cannot_be_booked(client, staff):
    row = row_for(client, staff, "Station Road Chapel")

    assert row["is_open"] is False
    assert row["remaining"] == 25
    assert row["can_book"] is False


def test_can_book_matches_what_the_booking_endpoint_allows(client, staff, old_mill, chapel):
    """The view must never offer a centre that POST /bookings would refuse, or the reverse."""
    book_new(client, staff, old_mill)
    book_new(client, staff, old_mill)

    for row in availability(client, staff):
        allowed = book_new(client, staff, row["id"]).status_code == 201
        assert allowed == row["can_book"], row["name"]


def test_remaining_never_goes_below_zero_when_capacity_is_lowered(app, client, staff, old_mill):
    """If capacity drops below the active bookings, show 0 remaining rather than a negative number."""
    book_new(client, staff, old_mill)
    book_new(client, staff, old_mill)
    with app.app_context():
        db.session.get(Centre, old_mill).capacity = 1
        db.session.commit()

    row = row_for(client, staff, "Old Mill Youth Club")

    assert row["booked"] == 2
    assert row["remaining"] == 0
    assert row["can_book"] is False


# Access


def test_availability_requires_staff(client, non_staff):
    assert client.get("/availability", headers=non_staff).status_code == 403


def test_availability_requires_sign_in(client):
    assert client.get("/availability").status_code == 401
