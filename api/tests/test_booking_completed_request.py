"""A completed support request cannot be given a booking (decision: Tobi, 3 Dec 2026, from Kayode's #15 review).

- Creating a booking for a completed request is refused with 409, and nothing is saved.
- Reactivating a cancelled booking for a completed request is refused the same way.
- Cancelling an existing booking for a completed request is still allowed.
- AI approval for a completed request is refused (it books through create_booking).
"""

from booking_helpers import book, booking_count

COMPLETED = {"error": "Support request is completed, so it cannot be booked"}


def complete(client, staff, request_id):
    response = client.patch(f"/support-requests/{request_id}", json={"status": "completed"}, headers=staff)
    assert response.status_code == 200


def test_booking_a_completed_request_is_409_and_not_saved(app, client, staff, riverside, support_request_id):
    complete(client, staff, support_request_id)
    before = booking_count(app)

    response = book(client, staff, riverside, support_request_id)

    assert response.status_code == 409
    assert response.get_json() == COMPLETED
    assert booking_count(app) == before


def test_reactivating_a_booking_for_a_completed_request_is_409(client, staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)
    complete(client, staff, support_request_id)

    response = client.patch(f"/bookings/{booking['id']}", json={"status": "active"}, headers=staff)

    assert response.status_code == 409
    assert response.get_json() == COMPLETED
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["status"] == "cancelled"


def test_cancelling_a_booking_for_a_completed_request_still_works(client, staff, riverside, support_request_id):
    booking = book(client, staff, riverside, support_request_id).get_json()
    complete(client, staff, support_request_id)

    response = client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)

    assert response.status_code == 200


def test_a_request_that_is_not_completed_can_still_be_booked(client, staff, riverside, support_request_id):
    assert book(client, staff, riverside, support_request_id).status_code == 201


def test_approving_ai_suggestion_for_completed_request_is_409(app, client, staff):
    body = {"requester_name": "Test Resident", "area": "North", "description": "Flat is very hot, needs cooling"}
    request_id = client.post("/support-requests", json=body, headers=staff).get_json()["id"]
    suggestion = client.post("/suggestions", json={"support_request_id": request_id}, headers=staff).get_json()
    complete(client, staff, request_id)
    before = booking_count(app)

    response = client.post(f"/suggestions/{suggestion['id']}/approve", headers=staff)

    assert response.status_code == 409
    assert booking_count(app) == before
