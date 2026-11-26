"""HTTP endpoints for cooling-space bookings.

The routes only translate between HTTP and the service layer: they read the JSON body, call
:mod:`heatshield_api.features.bookings.service`, and return JSON. Errors raised by the service
are turned into JSON responses by the shared error handlers (see ``shared/errors.py``).

Every route requires a signed-in staff member because bookings are operational records.

Implements user story US04b.
"""

from __future__ import annotations

from flask import Blueprint, jsonify
from flask.typing import ResponseReturnValue

from heatshield_api.features.bookings import service
from heatshield_api.shared.http import json_object
from heatshield_api.shared.security import current_actor, require_actor


def create_blueprint() -> Blueprint:
    """Build the blueprint holding the booking endpoints.

    Returns:
        A blueprint with ``POST /bookings``, ``GET /bookings/<id>`` and
        ``PATCH /bookings/<id>``.
    """
    bp = Blueprint("bookings", __name__)

    @bp.post("/bookings")
    @require_actor(staff=True)
    def create_booking() -> ResponseReturnValue:
        """Create a booking. Responds 201 with the new booking."""
        booking = service.create_booking(json_object(), created_by=current_actor().username)
        return jsonify(booking.to_dict()), 201

    @bp.get("/bookings/<int:booking_id>")
    @require_actor(staff=True)
    def get_booking(booking_id: int) -> ResponseReturnValue:
        """Return one booking, or 404 if it does not exist."""
        return jsonify(service.get_booking(booking_id).to_dict())

    @bp.patch("/bookings/<int:booking_id>")
    @require_actor(staff=True)
    def update_booking(booking_id: int) -> ResponseReturnValue:
        """Change a booking's centre and/or status. Responds 200 with the updated booking."""
        booking = service.update_booking(booking_id, json_object(), changed_by=current_actor().username)
        return jsonify(booking.to_dict())

    return bp
