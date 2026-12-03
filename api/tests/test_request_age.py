"""
HeatShield — US12c Age of unresolved requests: automated API tests

Author: Iwegbu Stephen
Student ID: 2528167
User Story: US12c — Age of unresolved requests (backend: created date and age)

Written before the feature code (test-first). Agreed rules (US12c development tasks):
  - Every new support request records its creation time (UTC), set by the API, never by the client.
  - Unresolved means status "pending" or "in_progress"; "completed" requests are resolved.
  - Age = whole minutes from creation to the API's current time, rounded down.
  - A missing creation time (requests saved before this change) or one in the future gives no age,
    with a short reason, instead of a wrong number.
  - Times come from one clock, which tests fix, so results are repeatable.

All data is fictional.
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from heatshield_api.shared.db import db

T0 = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)


class FixedClock:
    """A clock the tests move by hand."""

    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now = self.now + timedelta(**delta)


@pytest.fixture
def clock(app):
    fixed = FixedClock(T0)
    app.config["HEATSHIELD_CLOCK"] = fixed
    return fixed


def new_request(client, staff, area="North", **extra):
    body = {"requester_name": "Test Resident", "area": area, "description": "Needs a cool place", **extra}
    response = client.post("/support-requests", json=body, headers=staff)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def ages(client, staff):
    response = client.get("/support-requests/unresolved-age", headers=staff)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


# ---------- the creation time is recorded ----------


def test_us12c_new_request_records_its_creation_time(client, staff, clock):
    created = new_request(client, staff)

    assert created["created_at"] == "2026-12-02T10:00:00+00:00"


def test_us12c_creation_time_is_shown_when_one_request_is_read(client, staff, clock):
    created = new_request(client, staff)

    body = client.get(f"/support-requests/{created['id']}", headers=staff).get_json()

    assert body["created_at"] == "2026-12-02T10:00:00+00:00"


@pytest.mark.parametrize("field", ["created_at"])
def test_us12c_creation_time_cannot_be_sent_by_the_client(client, staff, clock, field):
    created = new_request(client, staff)

    on_create = client.post(
        "/support-requests",
        json={"requester_name": "A", "area": "North", "description": "x", field: "2020-01-01T00:00:00+00:00"},
        headers=staff,
    )
    on_update = client.patch(
        f"/support-requests/{created['id']}", json={field: "2020-01-01T00:00:00+00:00"}, headers=staff
    )

    assert on_create.status_code == 400
    assert on_update.status_code == 400


def test_us12c_editing_a_request_keeps_its_creation_time(client, staff, clock):
    created = new_request(client, staff)
    clock.advance(minutes=30)

    updated = client.patch(
        f"/support-requests/{created['id']}", json={"status": "in_progress"}, headers=staff
    ).get_json()

    assert updated["created_at"] == "2026-12-02T10:00:00+00:00"


# ---------- age of unresolved requests ----------


def test_us12c_age_is_whole_minutes_rounded_down(client, staff, clock):
    new_request(client, staff)
    clock.advance(minutes=59, seconds=59)

    body = ages(client, staff)

    assert body["as_of"] == "2026-12-02T10:59:59+00:00"
    assert [r["age_minutes"] for r in body["requests"]] == [59]


def test_us12c_pending_and_in_progress_count_completed_does_not(client, staff, clock):
    pending = new_request(client, staff)
    in_progress = new_request(client, staff)
    completed = new_request(client, staff)
    client.patch(f"/support-requests/{in_progress['id']}", json={"status": "in_progress"}, headers=staff)
    client.patch(f"/support-requests/{completed['id']}", json={"status": "completed"}, headers=staff)
    clock.advance(minutes=5)

    body = ages(client, staff)

    assert {r["id"] for r in body["requests"]} == {pending["id"], in_progress["id"]}


def test_us12c_oldest_unresolved_request_comes_first(client, staff, clock):
    first = new_request(client, staff)
    clock.advance(minutes=10)
    second = new_request(client, staff)
    clock.advance(minutes=10)

    body = ages(client, staff)

    assert [(r["id"], r["age_minutes"]) for r in body["requests"]] == [(first["id"], 20), (second["id"], 10)]


def test_us12c_resolving_a_request_removes_it_from_the_list(client, staff, clock):
    created = new_request(client, staff)
    client.patch(f"/support-requests/{created['id']}", json={"status": "completed"}, headers=staff)

    assert ages(client, staff)["requests"] == []


def test_us12c_no_requests_gives_an_empty_list(client, staff, clock):
    body = ages(client, staff)

    assert body == {"as_of": "2026-12-02T10:00:00+00:00", "requests": []}


def test_us12c_each_entry_has_what_the_dashboard_needs(client, staff, clock):
    created = new_request(client, staff, area="South", category="welfare_check", priority="high")
    clock.advance(minutes=3)

    entry = ages(client, staff)["requests"][0]

    assert entry == {
        "id": created["id"],
        "area": "South",
        "category": "welfare_check",
        "priority": "high",
        "status": "pending",
        "emergency_flag": False,
        "created_at": "2026-12-02T10:00:00+00:00",
        "age_minutes": 3,
        "age_note": None,
    }


def test_us12c_missing_creation_time_gives_no_age_and_a_reason(app, client, staff, clock):
    created = new_request(client, staff)
    with app.app_context():
        db.session.execute(text("UPDATE support_requests SET created_at = NULL WHERE id = :i"), {"i": created["id"]})
        db.session.commit()

    entry = ages(client, staff)["requests"][0]

    assert entry["age_minutes"] is None
    assert entry["age_note"] == "Creation time not recorded"


def test_us12c_future_creation_time_gives_no_age_and_a_reason(client, staff, clock):
    new_request(client, staff)
    clock.advance(minutes=-5)  # the clock now reads earlier than the creation time

    entry = ages(client, staff)["requests"][0]

    assert entry["age_minutes"] is None
    assert entry["age_note"] == "Creation time is in the future"


def test_us12c_requests_without_a_time_are_listed_after_those_with_one(app, client, staff, clock):
    legacy = new_request(client, staff)
    recent = new_request(client, staff)
    with app.app_context():
        db.session.execute(text("UPDATE support_requests SET created_at = NULL WHERE id = :i"), {"i": legacy["id"]})
        db.session.commit()

    body = ages(client, staff)

    assert [r["id"] for r in body["requests"]] == [recent["id"], legacy["id"]]


def test_us12c_age_list_needs_staff(client, non_staff):
    assert client.get("/support-requests/unresolved-age").status_code == 401
    assert client.get("/support-requests/unresolved-age", headers=non_staff).status_code == 403


def test_us12c_age_list_is_documented_in_openapi(client):
    spec = client.get("/openapi.json").get_json()

    assert "/support-requests/unresolved-age" in spec["paths"]
