"""Tests for US10f: concurrent or failed bookings cannot overbook.

The capacity, closed and one-booking-per-request checks in ``bookings/service.py`` read the
database and then save. Two requests arriving at the same moment can both pass the read before
either saves. US10f adds rules inside the database itself, which SQLite applies while it holds
the write lock, so they cannot be raced:

- a trigger refuses an active booking at a full or closed centre;
- a unique index allows one booking per support request unless it is cancelled.

The service turns a refusal from the database into the same 409 error as the normal checks,
and rolls back any failed save so no half-saved booking or audit entry remains.

Seed centres: Riverside (40 places), Old Mill (2 places), Station Road Chapel (closed).
"""

import threading

import pytest
from booking_helpers import book, booking_count, new_support_request
from flask_migrate import downgrade, upgrade
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from heatshield_api import Settings, create_app
from heatshield_api.features import audit
from heatshield_api.features.audit import AuditEntry
from heatshield_api.features.bookings import Booking, service
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import ConflictError

TOKEN = "test-service-token"
BEFORE_US10F = "5e2a9c4b7d10"


def audit_count(app):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(AuditEntry))


def active_at(app, centre_id):
    with app.app_context():
        query = (
            select(func.count()).select_from(Booking).where(Booking.centre_id == centre_id, Booking.status == "active")
        )
        return db.session.scalar(query)


@pytest.fixture
def stale_checks(monkeypatch):
    """Make the service's own checks see an empty centre, as a request that read before another saved would."""
    monkeypatch.setattr(service, "active_bookings_at", lambda *args, **kwargs: 0)


# AC1: two bookings for the last place at the same moment


def test_last_place_race_saves_exactly_one(app, client, staff, old_mill, stale_checks):
    """Both requests passed the capacity check; the database refuses the one that would overbook."""
    for _ in range(2):
        assert book(client, staff, old_mill, new_support_request(client, staff)).status_code == 201

    response = book(client, staff, old_mill, new_support_request(client, staff))

    assert response.status_code == 409
    assert response.get_json()["error"] == "Centre is full"  # the same error as US04b
    assert active_at(app, old_mill) == 2


def test_closed_centre_race_is_refused_by_the_database(app, client, staff, old_mill, monkeypatch):
    """A centre closed between the check and the save: the database still refuses the booking."""
    monkeypatch.setattr(service, "_check_centre_can_take", lambda *args, **kwargs: None)
    client.patch(f"/centres/{old_mill}", json={"is_open": False}, headers=staff)

    response = book(client, staff, old_mill, new_support_request(client, staff))

    assert response.status_code == 409
    assert response.get_json()["error"] == "Centre is closed"


def test_reactivating_into_a_full_centre_is_refused_by_the_database(app, client, staff, old_mill, stale_checks):
    first = book(client, staff, old_mill, new_support_request(client, staff)).get_json()["id"]
    client.patch(f"/bookings/{first}", json={"status": "cancelled"}, headers=staff)
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))

    response = client.patch(f"/bookings/{first}", json={"status": "active"}, headers=staff)

    assert response.status_code == 409
    assert response.get_json()["error"] == "Centre is full"
    assert active_at(app, old_mill) == 2


def test_moving_into_a_full_centre_is_refused_by_the_database(app, client, staff, old_mill, riverside, stale_checks):
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))
    elsewhere = book(client, staff, riverside, new_support_request(client, staff)).get_json()["id"]

    response = client.patch(f"/bookings/{elsewhere}", json={"centre_id": old_mill}, headers=staff)

    assert response.status_code == 409
    assert client.get(f"/bookings/{elsewhere}", headers=staff).get_json()["centre_id"] == riverside


def test_many_simultaneous_bookings_never_exceed_capacity(app, old_mill):
    """Ten threads book Old Mill (2 places) at once: exactly two succeed and eight get 409."""
    clients = [app.test_client() for _ in range(10)]
    staff = {"HeatShield-Service-Token": TOKEN, "HeatShield-Actor": "sam", "HeatShield-Actor-Role": "staff"}
    request_ids = [new_support_request(clients[0], staff) for _ in range(10)]
    start = threading.Barrier(10)
    codes = []

    def attempt(client, request_id):
        start.wait()
        codes.append(book(client, staff, old_mill, request_id).status_code)

    threads = [threading.Thread(target=attempt, args=pair) for pair in zip(clients, request_ids, strict=True)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(codes) == [201, 201] + [409] * 8
    assert active_at(app, old_mill) == 2


# One live booking per support request (requested by Oluwatobi for his double-booking fix)


def test_one_request_cannot_hold_two_live_bookings_even_if_checks_are_raced(app, client, staff, riverside, old_mill):
    request_id = new_support_request(client, staff)
    book(client, staff, riverside, request_id)

    with app.app_context(), pytest.raises(IntegrityError):
        db.session.add(Booking(centre_id=old_mill, support_request_id=request_id, status="active", created_by="sam"))
        db.session.commit()


def test_a_cancelled_booking_does_not_block_a_new_one(app, client, staff, riverside, old_mill):
    request_id = new_support_request(client, staff)
    first = book(client, staff, riverside, request_id).get_json()["id"]
    client.patch(f"/bookings/{first}", json={"status": "cancelled"}, headers=staff)

    assert book(client, staff, old_mill, request_id).status_code == 201


def test_second_live_booking_for_a_request_is_409_not_500(app, client, staff, riverside, old_mill):
    request_id = new_support_request(client, staff)
    book(client, staff, riverside, request_id)

    response = book(client, staff, old_mill, request_id)

    assert response.status_code == 409
    assert booking_count(app) == 1


def test_flagged_booking_still_counts_as_the_requests_booking(app, client, staff, riverside, old_mill):
    """After a closure the person keeps one booking, to be moved rather than duplicated."""
    request_id = new_support_request(client, staff)
    book(client, staff, riverside, request_id)
    client.patch(f"/centres/{riverside}", json={"is_open": False}, headers=staff)

    assert book(client, staff, old_mill, request_id).status_code == 409


# AC2: a refused booking changes nothing


def test_refused_race_leaves_counts_and_audit_unchanged(app, client, staff, old_mill, stale_checks):
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))
    request_id = new_support_request(client, staff)
    bookings_before, audit_before = booking_count(app), audit_count(app)
    request_before = client.get(f"/support-requests/{request_id}", headers=staff).get_json()

    book(client, staff, old_mill, request_id)

    assert booking_count(app) == bookings_before
    assert audit_count(app) == audit_before
    assert client.get(f"/support-requests/{request_id}", headers=staff).get_json() == request_before


# AC3: a save that fails part-way leaves nothing half-saved


def test_failure_after_the_booking_is_written_rolls_everything_back(app, client, staff, riverside, monkeypatch):
    request_id = new_support_request(client, staff)
    bookings_before, audit_before = booking_count(app), audit_count(app)

    def broken_record(**kwargs):
        raise RuntimeError("simulated database failure while writing the audit entry")

    monkeypatch.setattr(audit, "record", broken_record)
    with app.app_context():
        with pytest.raises(RuntimeError):
            service.create_booking({"centre_id": riverside, "support_request_id": request_id}, created_by="sam")
        # Counted in the same session: without a rollback the half-saved booking would still be visible here.
        assert db.session.scalar(select(func.count()).select_from(Booking)) == bookings_before

    assert booking_count(app) == bookings_before
    assert audit_count(app) == audit_before


def test_failure_during_an_update_rolls_back(app, client, staff, riverside, old_mill, monkeypatch):
    booking_id = book(client, staff, riverside, new_support_request(client, staff)).get_json()["id"]

    def broken_record(**kwargs):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(audit, "record", broken_record)
    with app.app_context():
        with pytest.raises(RuntimeError):
            service.update_booking(booking_id, {"centre_id": old_mill}, changed_by="sam")
        # A query in the same session would flush and see the half-made change if it were not rolled back.
        assert db.session.scalar(select(Booking.centre_id).where(Booking.id == booking_id)) == riverside


def test_database_refusal_inside_the_service_raises_conflict_and_rolls_back(app, client, staff, old_mill, stale_checks):
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))
    request_id = new_support_request(client, staff)

    with app.app_context():
        with pytest.raises(ConflictError, match=r"^Centre is full$"):
            service.create_booking({"centre_id": old_mill, "support_request_id": request_id}, created_by="sam")
        assert db.session.scalar(select(func.count()).select_from(Booking)) == 2


# AC4: the US04b and US08d scenarios still pass (they live in test_bookings.py and
# test_approval_recheck.py and run in the same suite). Normal refusals still use the app checks:


def test_normal_full_centre_refusal_is_unchanged(client, staff, old_mill):
    for _ in range(2):
        book(client, staff, old_mill, new_support_request(client, staff))

    response = book(client, staff, old_mill, new_support_request(client, staff))

    assert response.status_code == 409
    assert response.get_json()["error"] == "Centre is full"


# Migration


def test_us10f_migration_upgrades_existing_double_bookings_and_downgrades(tmp_path):
    """Databases may already hold a request with two live bookings (the bug Oluwatobi found). The upgrade
    keeps the oldest and cancels the rest, so the unique index can be created instead of failing."""
    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'm.sqlite3'}", service_token=TOKEN, testing=True))
    with app.app_context():
        upgrade(revision=BEFORE_US10F)
        for sql in (
            "INSERT INTO centres (name, area, capacity, is_open) VALUES ('Hall', 'North', 5, 1)",
            "INSERT INTO support_requests (requester_name, area, description, status, category, priority, "
            "emergency_flag, emergency_terms) VALUES ('A', 'North', 'x', 'pending', 'other', 'low', 0, '[]')",
            "INSERT INTO bookings (centre_id, support_request_id, status, created_by) VALUES (1, 1, 'active', 'sam')",
            "INSERT INTO bookings (centre_id, support_request_id, status, created_by) VALUES (1, 1, 'active', 'sam')",
        ):
            db.session.execute(text(sql))
        db.session.commit()

        upgrade()
        statuses = db.session.execute(text("SELECT status FROM bookings ORDER BY id")).scalars().all()
        assert statuses == ["active", "cancelled"]

        downgrade(revision=BEFORE_US10F)
        db.session.execute(text("UPDATE bookings SET status = 'active'"))  # the rules are gone again
        db.session.commit()
        upgrade()
        assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1
