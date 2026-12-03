"""US06a role-based permissions, checked across every kind of endpoint the story names.

Criteria 1 to 3: for a status change, a booking, a reassignment (moving a booking, and closing a
centre, which reassigns its bookings) and an AI-suggestion approval:
- a caller who is not signed in gets 401 and nothing is saved;
- a signed-in non-staff caller gets 403 and nothing is saved;
- a staff caller making the same change with valid data succeeds.

Each case returns a snapshot of what the change would alter, so "nothing is saved" is checked by
comparing the snapshot before and after the refused call.
"""

import pytest
from booking_helpers import book, booking_count, new_support_request

HEAT = "Elderly resident in North with no air conditioning, struggling in the heat"


def _status_change(client, staff, app, centres):
    request_id = new_support_request(client, staff)
    return (
        ("patch", f"/support-requests/{request_id}", {"status": "in_progress"}),
        lambda: client.get(f"/support-requests/{request_id}", headers=staff).get_json()["status"],
    )


def _create_booking(client, staff, app, centres):
    body = {"centre_id": centres["riverside"], "support_request_id": new_support_request(client, staff)}
    return ("post", "/bookings", body), lambda: booking_count(app)


def _move_booking(client, staff, app, centres):
    booking = book(client, staff, centres["riverside"], new_support_request(client, staff)).get_json()
    return (
        ("patch", f"/bookings/{booking['id']}", {"centre_id": centres["old_mill"]}),
        lambda: client.get(f"/bookings/{booking['id']}", headers=staff).get_json(),
    )


def _close_centre(client, staff, app, centres):
    booking = book(client, staff, centres["riverside"], new_support_request(client, staff)).get_json()

    def snapshot():
        is_open = {c["id"]: c["is_open"] for c in client.get("/centres", headers=staff).get_json()}
        return is_open[centres["riverside"]], client.get(f"/bookings/{booking['id']}", headers=staff).get_json()

    return ("patch", f"/centres/{centres['riverside']}", {"is_open": False}), snapshot


def _approve_suggestion(client, staff, app, centres):
    body = {"requester_name": "Test Resident", "area": "North", "description": HEAT}
    request_id = client.post("/support-requests", json=body, headers=staff).get_json()["id"]
    suggestion = client.post("/suggestions", json={"support_request_id": request_id}, headers=staff).get_json()
    return (
        ("post", f"/suggestions/{suggestion['id']}/approve", {}),
        lambda: (
            client.get(f"/suggestions/{suggestion['id']}", headers=staff).get_json()["status"],
            booking_count(app),
        ),
    )


CASES = {
    "status change": _status_change,
    "create booking": _create_booking,
    "reassign booking": _move_booking,
    "close centre": _close_centre,
    "approve AI suggestion": _approve_suggestion,
}


@pytest.fixture
def centres(riverside, old_mill):
    return {"riverside": riverside, "old_mill": old_mill}


def _send(client, call, headers=None):
    method, url, body = call
    return getattr(client, method)(url, json=body, headers=headers or {})


@pytest.mark.parametrize("case", CASES)
def test_signed_out_caller_gets_401_and_nothing_is_saved(app, client, staff, centres, case):
    call, snapshot = CASES[case](client, staff, app, centres)
    before = snapshot()
    assert _send(client, call).status_code == 401
    assert snapshot() == before


@pytest.mark.parametrize("case", CASES)
def test_non_staff_caller_gets_403_and_nothing_is_saved(app, client, staff, non_staff, centres, case):
    call, snapshot = CASES[case](client, staff, app, centres)
    before = snapshot()
    assert _send(client, call, non_staff).status_code == 403
    assert snapshot() == before


@pytest.mark.parametrize("case", CASES)
def test_staff_caller_with_valid_data_succeeds(app, client, staff, centres, case):
    call, snapshot = CASES[case](client, staff, app, centres)
    before = snapshot()
    assert _send(client, call, staff).status_code in (200, 201)
    assert snapshot() != before
