"""HTTP endpoints for cooling-space bookings.

The routes only translate between HTTP and the service layer: they read the JSON body, call
:mod:`heatshield_api.features.bookings.service`, and return JSON. Errors raised by the service
are turned into JSON responses by the shared error handlers (see ``shared/errors.py``).

Every route requires a signed-in staff member because bookings are operational records.

Implements user story US04b, plus ``GET /availability`` for US07b.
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
        A blueprint with ``POST /bookings``, ``GET /bookings/<id>``,
        ``PATCH /bookings/<id>`` and ``GET /availability``.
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
        return jsonify(service.update_booking(booking_id, json_object()).to_dict())

    @bp.get("/availability")
    @require_actor(staff=True)
    def list_availability() -> ResponseReturnValue:
        """Return each centre's capacity, booked and remaining places, and whether it can be booked."""
        return jsonify(service.centre_availability())

    return bp
