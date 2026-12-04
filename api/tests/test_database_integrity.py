"""
HeatShield — Sprint 2 database review: integrity tests

Author: Iwegbu Stephen
Student ID: 2528167
Work item: Database review (normalisation, keys, constraints), requested by the Product Owner for Sprint 2

Written before the fixes (test-first). They prove that the database itself, not only the API,
refuses records that break the agreed relationships and allowed values:
  - Foreign keys are enforced on SQLite (it ignores them unless switched on for each connection).
  - Category and priority only accept the values the API allows, like status already does.
  - Migrations still run with foreign keys switched on, and leave them on afterwards.
"""

import pytest
from flask_migrate import downgrade, upgrade
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from heatshield_api import Settings, create_app
from heatshield_api.shared.db import db

TOKEN = "test-service-token"


def insert(sql, **params):
    db.session.execute(text(sql), params)
    db.session.commit()


def test_review_foreign_keys_are_switched_on(app):
    with app.app_context():
        assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_review_booking_for_unknown_centre_is_refused(app, support_request_id):
    with app.app_context(), pytest.raises(IntegrityError):
        insert(
            "INSERT INTO bookings (centre_id, support_request_id, status, created_by) "
            "VALUES (999, :r, 'active', 'sam')",
            r=support_request_id,
        )


def test_review_booking_for_unknown_request_is_refused(app, riverside):
    with app.app_context(), pytest.raises(IntegrityError):
        insert(
            "INSERT INTO bookings (centre_id, support_request_id, status, created_by) "
            "VALUES (:c, 999, 'active', 'sam')",
            c=riverside,
        )


def test_review_suggestion_for_unknown_request_is_refused(app):
    with app.app_context(), pytest.raises(IntegrityError):
        insert(
            "INSERT INTO suggestions (support_request_id, summary, category, priority, rationale, support_option, "
            "missing_fields, provenance, status, created_by) "
            "VALUES (999, 's', 'other', 'low', 'r', 'o', '[]', 'authored_fixture', 'pending', 'sam')"
        )


def test_review_request_that_still_has_bookings_cannot_be_deleted(app, client, staff, support_request_id, riverside):
    client.post("/bookings", json={"centre_id": riverside, "support_request_id": support_request_id}, headers=staff)

    with app.app_context(), pytest.raises(IntegrityError):
        insert("DELETE FROM support_requests WHERE id = :r", r=support_request_id)


@pytest.mark.parametrize(
    ("column", "value"),
    [("category", "not_a_category"), ("priority", "urgent")],
)
def test_review_request_with_value_outside_the_allowed_list_is_refused(app, column, value):
    values = {"category": "other", "priority": "medium", column: value}
    with app.app_context(), pytest.raises(IntegrityError):
        insert(
            "INSERT INTO support_requests (requester_name, area, description, status, category, priority, "
            "emergency_flag, emergency_terms) VALUES ('A', 'North', 'x', 'pending', :category, :priority, 0, '[]')",
            **values,
        )


def test_review_valid_rows_are_still_accepted(app, riverside):
    with app.app_context():
        insert(
            "INSERT INTO support_requests (requester_name, area, description, status, category, priority, "
            "emergency_flag, emergency_terms) VALUES ('A', 'North', 'x', 'pending', 'welfare_check', 'high', 0, '[]')"
        )
        request_id = db.session.execute(text("SELECT max(id) FROM support_requests")).scalar()
        insert(
            "INSERT INTO bookings (centre_id, support_request_id, status, created_by) VALUES (:c, :r, 'active', 'sam')",
            c=riverside,
            r=request_id,
        )

        count = db.session.execute(
            text("SELECT count(*) FROM bookings WHERE support_request_id = :r"), {"r": request_id}
        ).scalar()
        assert count == 1


def test_review_migrations_run_with_existing_data_and_leave_foreign_keys_on(tmp_path):
    """Rebuilding tables in a migration must not trip the foreign keys, and must not switch them off for later use."""
    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'm.sqlite3'}", service_token=TOKEN, testing=True))
    with app.app_context():
        upgrade(revision="c7e169ca1f6d")  # the database before this change
        insert("INSERT INTO centres (name, area, capacity, is_open) VALUES ('Test Hall', 'North', 5, 1)")
        insert(
            "INSERT INTO support_requests (requester_name, area, description, status, category, priority, "
            "emergency_flag, emergency_terms) VALUES ('A', 'North', 'x', 'pending', 'other', 'low', 0, '[]')"
        )
        insert(
            "INSERT INTO bookings (centre_id, support_request_id, status, created_by) VALUES (1, 1, 'active', 'sam')"
        )

        upgrade()
        downgrade(revision="c7e169ca1f6d")
        upgrade()

        row = db.session.execute(text("SELECT category, priority, created_at FROM support_requests")).one()
        assert tuple(row) == ("other", "low", None)  # kept; time unknown for requests saved before US12c
        assert db.session.execute(text("SELECT count(*) FROM bookings")).scalar() == 1
        assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1
