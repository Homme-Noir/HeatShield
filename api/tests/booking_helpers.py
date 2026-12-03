"""Plain helper functions shared by the booking and availability tests.

Fixtures live in ``conftest.py`` (pytest finds those automatically). These are ordinary
functions, so test modules import them: ``from booking_helpers import book``. The import works
because ``pyproject.toml`` puts ``api/tests`` on the pytest path.
"""

from sqlalchemy import func, select

from heatshield_api.features.bookings import Booking
from heatshield_api.features.centres import Centre
from heatshield_api.shared.db import db


def booking_count(app):
    """Return how many bookings are stored, to prove a refused request saved nothing."""
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(Booking))


def set_centre_open(app, centre_id, is_open):
    """Open or close a centre directly in the database, skipping PATCH /centres/<id> and its audit entry."""
    with app.app_context():
        db.session.get(Centre, centre_id).is_open = is_open
        db.session.commit()


def centre_id(client, staff, name):
    """Look up a seed centre's id by name, so tests do not depend on insertion order."""
    return next(c["id"] for c in client.get("/centres", headers=staff).get_json() if c["name"] == name)


def book(client, staff, centre, support_request):
    """Send a create-booking request and return the raw response."""
    return client.post("/bookings", json={"centre_id": centre, "support_request_id": support_request}, headers=staff)


def new_support_request(client, staff, status="pending"):
    """Create a support request, move it to ``status`` if that is not the default, and return its id."""
    body = {"requester_name": "Test Resident", "area": "North", "description": "Needs a cool place this afternoon"}
    request_id = client.post("/support-requests", json=body, headers=staff).get_json()["id"]
    if status != "pending":
        client.patch(f"/support-requests/{request_id}", json={"status": status}, headers=staff)
    return request_id
