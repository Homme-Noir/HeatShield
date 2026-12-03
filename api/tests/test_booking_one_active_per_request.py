"""A support request may hold at most one active booking (fixes the double-booking defect in US04b).

Decisions (Tobi, 3 Dec 2026):
- Any booking that is not cancelled counts as "already booked" (updated 3 Dec: this will include
  the planned "needs reassignment" status for closed centres); a cancelled one does not.
- A second active booking for the same request is refused with 409, and nothing is saved.
- Reactivating a cancelled booking while the request has another active booking is refused the
  same way. The message names the active booking and says it must be cancelled first.
- When the request is already booked and the centre is also full or closed, "already booked" is
  reported first (one error per response, as everywhere else in the API).
- Simultaneous requests are out of scope here (a database rule is planned under US10f).
"""

from booking_helpers import book, booking_count


def already_booked(booking_id):
    """The 409 message, which names the active booking so staff know which one to cancel."""
    return {"error": f"Support request already has an active booking (#{booking_id}); cancel it first"}


def test_second_active_booking_for_same_request_is_409_and_not_saved(app, client, staff, riverside, support_request_id):
    first = book(client, staff, riverside, support_request_id).get_json()
    before = booking_count(app)

    response = book(client, staff, riverside, support_request_id)

    assert response.status_code == 409
    assert response.get_json() == already_booked(first["id"])
    assert booking_count(app) == before


def test_second_booking_at_a_different_centre_is_also_409(client, staff, riverside, old_mill, support_request_id):
    first = book(client, staff, riverside, support_request_id).get_json()

    response = book(client, staff, old_mill, support_request_id)

    assert response.status_code == 409
    assert response.get_json() == already_booked(first["id"])


def test_request_whose_booking_was_cancelled_can_be_booked_again(client, staff, riverside, support_request_id):
    first = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{first['id']}", json={"status": "cancelled"}, headers=staff)

    response = book(client, staff, riverside, support_request_id)

    assert response.status_code == 201


def test_reactivating_while_another_booking_is_active_is_409_and_unchanged(
    client, staff, riverside, old_mill, support_request_id
):
    old = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{old['id']}", json={"status": "cancelled"}, headers=staff)
    current = book(client, staff, old_mill, support_request_id).get_json()

    response = client.patch(f"/bookings/{old['id']}", json={"status": "active"}, headers=staff)

    assert response.status_code == 409
    assert response.get_json() == already_booked(current["id"])
    assert client.get(f"/bookings/{old['id']}", headers=staff).get_json()["status"] == "cancelled"


def test_moving_an_active_booking_to_another_centre_still_works(client, staff, riverside, old_mill, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()

    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["centre_id"] == old_mill


def test_reactivating_the_only_booking_still_works(client, staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)

    response = client.patch(f"/bookings/{booking['id']}", json={"status": "active"}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["status"] == "active"


def test_approving_ai_suggestion_for_already_booked_request_is_409_and_stays_pending(app, client, staff, riverside):
    body = {"requester_name": "Test Resident", "area": "East", "description": "Flat is very hot, needs cooling"}
    request_id = client.post("/support-requests", json=body, headers=staff).get_json()["id"]
    suggestion = client.post("/suggestions", json={"support_request_id": request_id}, headers=staff).get_json()
    first = book(client, staff, riverside, request_id).get_json()
    before = booking_count(app)

    response = client.post(f"/suggestions/{suggestion['id']}/approve", headers=staff)

    assert response.status_code == 409
    assert response.get_json() == already_booked(first["id"])
    assert booking_count(app) == before
    assert client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"] == "pending"


def test_already_booked_is_reported_before_a_full_or_closed_centre(
    client, staff, riverside, chapel, support_request_id
):
    first = book(client, staff, riverside, support_request_id).get_json()

    response = book(client, staff, chapel, support_request_id)  # chapel is closed in the seed data

    assert response.status_code == 409
    assert response.get_json() == already_booked(first["id"])
