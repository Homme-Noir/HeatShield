"""Centre-closure change request: the API (decisions D2 and D5, Tobi, 3 Dec 2026).

- Staff close or reopen a centre with PATCH /centres/<id> {"is_open": false|true}; others get 401/403.
- Closing and reopening are audited (who and when), as is each booking that closing flags.
- Closing again, or reopening an open centre, is refused with 409.
- Closing moves the centre's active bookings to "needs_reassignment"; they stop holding a place there.
- Moving a flagged booking to an open centre with room makes it active again (capacity checked as usual).
- Reopening does not unflag bookings: staff decide each one. Flagged bookings can be cancelled.
- Staff cannot set "needs_reassignment" by hand; only closing a centre does.
- GET /bookings lists bookings for staff, filtered by centre, status and support request.
"""

import pytest
from booking_helpers import book, new_support_request

FLAG = "needs_reassignment"


def close(client, who, centre):
    return client.patch(f"/centres/{centre}", json={"is_open": False}, headers=who)


def reopen(client, who, centre):
    return client.patch(f"/centres/{centre}", json={"is_open": True}, headers=who)


def audit(client, staff, item_type, item_id):
    return client.get(f"/audit?item_type={item_type}&item_id={item_id}", headers=staff).get_json()


# Closing and reopening


def test_staff_close_a_centre(client, staff, riverside):
    response = close(client, staff, riverside)
    assert response.status_code == 200
    assert response.get_json()["is_open"] is False


def test_staff_reopen_a_closed_centre(client, staff, riverside):
    close(client, staff, riverside)
    response = reopen(client, staff, riverside)
    assert response.status_code == 200
    assert response.get_json()["is_open"] is True


def test_closing_a_closed_centre_is_409(client, staff, chapel):
    response = close(client, staff, chapel)
    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is already closed"}


def test_reopening_an_open_centre_is_409(client, staff, riverside):
    response = reopen(client, staff, riverside)
    assert response.status_code == 409
    assert response.get_json() == {"error": "Centre is already open"}


def test_non_staff_cannot_close_and_nothing_changes(client, staff, non_staff, riverside):
    assert close(client, non_staff, riverside).status_code == 403
    centres = {c["id"]: c for c in client.get("/centres", headers=staff).get_json()}
    assert centres[riverside]["is_open"] is True


def test_signed_out_caller_cannot_close(client, riverside):
    assert client.patch(f"/centres/{riverside}", json={"is_open": False}).status_code == 401


@pytest.mark.parametrize(
    "body",
    [{}, {"is_open": "no"}, {"is_open": 0}, {"is_open": False, "name": "x"}, [], None],
)
def test_invalid_bodies_are_400(client, staff, riverside, body):
    kwargs = {"data": "null", "content_type": "application/json"} if body is None else {"json": body}
    assert client.patch(f"/centres/{riverside}", headers=staff, **kwargs).status_code == 400


@pytest.mark.parametrize("centre", [999999, 99999999999999999999])
def test_unknown_centre_is_404(client, staff, centre):
    response = client.patch(f"/centres/{centre}", json={"is_open": False}, headers=staff)
    assert response.status_code == 404
    assert response.get_json() == {"error": "Centre not found"}


def test_closing_and_reopening_are_audited(client, staff, riverside):
    close(client, staff, riverside)
    reopen(client, staff, riverside)
    entries = audit(client, staff, "centre", riverside)
    assert [e["action"] for e in entries] == ["closed", "reopened"]
    assert all(e["actor"] == "sam" for e in entries)


# What closing does to bookings


def test_closing_flags_active_bookings_and_leaves_cancelled_ones(client, staff, riverside):
    active = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    cancelled = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    client.patch(f"/bookings/{cancelled['id']}", json={"status": "cancelled"}, headers=staff)

    close(client, staff, riverside)

    assert client.get(f"/bookings/{active['id']}", headers=staff).get_json()["status"] == FLAG
    assert client.get(f"/bookings/{cancelled['id']}", headers=staff).get_json()["status"] == "cancelled"


def test_each_flagged_booking_is_audited(client, staff, riverside):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)
    last = audit(client, staff, "booking", booking["id"])[-1]
    assert last["action"] == "flagged_for_reassignment"
    assert last["actor"] == "sam"


def test_flagged_bookings_stop_holding_places(client, staff, app, old_mill):
    # Old Mill has 2 places. Fill it, close it, reopen it: the flagged bookings no longer count.
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))
    close(client, staff, old_mill)
    reopen(client, staff, old_mill)
    assert book(client, staff, old_mill, new_support_request(client, staff)).status_code == 201


def test_reopening_leaves_bookings_flagged(client, staff, riverside):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)
    reopen(client, staff, riverside)
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["status"] == FLAG


# Reassigning or cancelling flagged bookings


def test_moving_a_flagged_booking_to_an_open_centre_makes_it_active(client, staff, riverside, old_mill):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)

    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=staff)

    assert response.status_code == 200
    assert response.get_json()["status"] == "active"
    assert response.get_json()["centre_id"] == old_mill
    assert audit(client, staff, "booking", booking["id"])[-1]["action"] == "reassigned"


def test_moving_a_flagged_booking_to_a_full_centre_is_409_and_it_stays_flagged(client, staff, riverside, old_mill):
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)

    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=staff)

    assert response.status_code == 409
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["status"] == FLAG


def test_moving_a_flagged_booking_to_a_closed_centre_is_409(client, staff, riverside, chapel):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)
    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": chapel}, headers=staff)
    assert response.status_code == 409


def test_a_flagged_booking_can_be_cancelled(client, staff, riverside):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)
    response = client.patch(f"/bookings/{booking['id']}", json={"status": "cancelled"}, headers=staff)
    assert response.status_code == 200
    assert response.get_json()["status"] == "cancelled"


def test_staff_cannot_set_needs_reassignment_by_hand(client, staff, riverside):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    response = client.patch(f"/bookings/{booking['id']}", json={"status": FLAG}, headers=staff)
    assert response.status_code == 400
    assert client.get(f"/bookings/{booking['id']}", headers=staff).get_json()["status"] == "active"


def test_non_staff_cannot_reassign(client, staff, non_staff, riverside, old_mill):
    booking = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)
    response = client.patch(f"/bookings/{booking['id']}", json={"centre_id": old_mill}, headers=non_staff)
    assert response.status_code == 403


# Listing bookings


def test_staff_list_flagged_bookings_at_a_centre(client, staff, riverside, old_mill):
    flagged = book(client, staff, riverside, new_support_request(client, staff)).get_json()
    elsewhere = book(client, staff, old_mill, new_support_request(client, staff)).get_json()
    close(client, staff, riverside)

    rows = client.get(f"/bookings?centre_id={riverside}&status={FLAG}", headers=staff).get_json()

    ids = [b["id"] for b in rows]
    assert flagged["id"] in ids
    assert elsewhere["id"] not in ids
    assert all(b["status"] == FLAG and b["centre_id"] == riverside for b in rows)


def test_list_filters_by_support_request(client, staff, riverside):
    request_id = new_support_request(client, staff)
    booking = book(client, staff, riverside, request_id).get_json()
    book(client, staff, riverside, new_support_request(client, staff))
    rows = client.get(f"/bookings?support_request_id={request_id}", headers=staff).get_json()
    assert [b["id"] for b in rows] == [booking["id"]]


def test_list_without_filters_returns_every_booking(client, staff, riverside):
    book(client, staff, riverside, new_support_request(client, staff))
    book(client, staff, riverside, new_support_request(client, staff))
    assert len(client.get("/bookings", headers=staff).get_json()) == 2


BAD_FILTERS = ["status=nope", "centre_id=abc", "centre_id=0", "support_request_id=-1", "colour=red"]


@pytest.mark.parametrize("query", BAD_FILTERS)
def test_list_rejects_bad_filters(client, staff, query):
    assert client.get(f"/bookings?{query}", headers=staff).status_code == 400


def test_list_is_staff_only(client, non_staff):
    assert client.get("/bookings", headers=non_staff).status_code == 403
    assert client.get("/bookings").status_code == 401


def test_huge_centre_id_filter_is_400_not_500(client, staff):
    assert client.get("/bookings?centre_id=99999999999999999999", headers=staff).status_code == 400
