"""US04b HTTP routes for bookings. Thin: read the request, call the service, return JSON."""

from __future__ import annotations

from flask import Blueprint, jsonify
from flask.typing import ResponseReturnValue

from heatshield_api.features.bookings import service
from heatshield_api.shared.http import json_object
from heatshield_api.shared.security import current_actor, require_actor


def create_blueprint() -> Blueprint:
    bp = Blueprint("bookings", __name__)

    @bp.post("/bookings")
    @require_actor(staff=True)
    def create_booking() -> ResponseReturnValue:
        booking = service.create_booking(json_object(), created_by=current_actor().username)
        return jsonify(booking.to_dict()), 201

    @bp.get("/bookings/<int:booking_id>")
    @require_actor(staff=True)
    def get_booking(booking_id: int) -> ResponseReturnValue:
        return jsonify(service.get_booking(booking_id).to_dict())

    @bp.patch("/bookings/<int:booking_id>")
    @require_actor(staff=True)
    def update_booking(booking_id: int) -> ResponseReturnValue:
        return jsonify(service.update_booking(booking_id, json_object()).to_dict())

    return bp
