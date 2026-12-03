"""HTTP endpoints for cooling-space bookings.

The routes only translate between HTTP and the service layer: they read the JSON body, call
:mod:`heatshield_api.features.bookings.service`, and return the booking. Errors raised by the
service are turned into JSON responses by the shared error handlers (see ``shared/errors.py``).
Each route lists those error statuses with ``alt_response`` so they appear in ``/docs``.

Every route requires a signed-in staff member because bookings are operational records.

Implements user story US04b.
"""

from __future__ import annotations

from typing import Any

from flask import request
from flask_smorest import Blueprint

from heatshield_api.features.bookings import service
from heatshield_api.features.bookings.schemas import BookingCreateSchema, BookingSchema, BookingUpdateSchema
from heatshield_api.shared.http import json_object
from heatshield_api.shared.openapi import AUTH_REQUIRED, ApiErrorSchema
from heatshield_api.shared.security import current_actor, require_actor


def _body(schema: type) -> dict[str, Any]:
    """Describe a JSON request body in the OpenAPI description without validating it."""
    return {"required": True, "content": {"application/json": {"schema": schema}}}


def create_blueprint() -> Blueprint:
    """Build the blueprint holding the booking endpoints.

    Returns:
        A blueprint with ``POST /bookings``, ``GET /bookings/<id>`` and
        ``PATCH /bookings/<id>``, to register with ``api.register_blueprint``.
    """
    bp = Blueprint("bookings", __name__, description="Cooling-space bookings")

    @bp.get("/bookings")
    @bp.doc(
        summary="List bookings",
        description="Oldest first. Optional filters: centre_id, status, support_request_id.",
        security=AUTH_REQUIRED,
    )
    @bp.response(200, BookingSchema(many=True))
    @bp.alt_response(400, schema=ApiErrorSchema, description="Unknown filter or invalid filter value")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @require_actor(staff=True)
    def list_bookings() -> list[dict[str, Any]]:
        """List bookings, for example the ones a centre closure flagged."""
        return [b.to_dict() for b in service.list_bookings(request.args.to_dict())]

    @bp.post("/bookings")
    @bp.doc(summary="Book a place at a cooling centre", security=AUTH_REQUIRED, requestBody=_body(BookingCreateSchema))
    @bp.response(201, BookingSchema)
    @bp.alt_response(400, schema=ApiErrorSchema, description="Invalid, missing or unknown fields")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Centre or support request not found")
    @bp.alt_response(409, schema=ApiErrorSchema, description="Centre is closed or full")
    @require_actor(staff=True)
    def create_booking() -> dict[str, Any]:
        """Create a booking. Responds 201 with the new booking."""
        return service.create_booking(json_object(), created_by=current_actor().username).to_dict()

    @bp.get("/bookings/<int:booking_id>")
    @bp.doc(summary="Get one booking", security=AUTH_REQUIRED)
    @bp.response(200, BookingSchema)
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Booking not found")
    @require_actor(staff=True)
    def get_booking(booking_id: int) -> dict[str, Any]:
        """Return one booking, or 404 if it does not exist."""
        return service.get_booking(booking_id).to_dict()

    @bp.patch("/bookings/<int:booking_id>")
    @bp.doc(
        summary="Move or cancel a booking",
        description="Moving an active booking, or reactivating a cancelled one, re-checks the centre.",
        security=AUTH_REQUIRED,
        requestBody=_body(BookingUpdateSchema),
    )
    @bp.response(200, BookingSchema)
    @bp.alt_response(400, schema=ApiErrorSchema, description="Empty body, unknown field or invalid value")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Booking or new centre not found")
    @bp.alt_response(409, schema=ApiErrorSchema, description="Centre is closed or full")
    @require_actor(staff=True)
    def update_booking(booking_id: int) -> dict[str, Any]:
        """Change a booking's centre and/or status. Responds 200 with the updated booking."""
        return service.update_booking(booking_id, json_object(), changed_by=current_actor().username).to_dict()

    return bp
