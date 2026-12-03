"""HTTP routes for centres: listing them, and closing or reopening one (centre-closure change request)."""

from __future__ import annotations

from typing import Any

from flask_smorest import Blueprint

from heatshield_api.features.centres import service
from heatshield_api.features.centres.models import Centre
from heatshield_api.features.centres.schemas import CentreOpenSchema, CentreSchema
from heatshield_api.shared.db import db
from heatshield_api.shared.http import json_object
from heatshield_api.shared.openapi import AUTH_REQUIRED, ApiErrorSchema
from heatshield_api.shared.security import current_actor, require_actor


def create_blueprint() -> Blueprint:
    bp = Blueprint("centres", __name__, description="Cooling centres")

    @bp.get("/centres")
    @bp.doc(summary="List cooling centres", description="Every centre, sorted by name.", security=AUTH_REQUIRED)
    @bp.response(200, CentreSchema(many=True))
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @require_actor()
    def list_centres() -> list[dict[str, Any]]:
        centres = db.session.scalars(db.select(Centre).order_by(Centre.name)).all()
        return [c.to_dict() for c in centres]

    @bp.patch("/centres/<int:centre_id>")
    @bp.doc(
        summary="Close or reopen a centre",
        description=(
            "Closing flags the centre's active bookings as needs_reassignment, so they stop holding places. "
            "Reopening leaves them flagged for staff to move or cancel."
        ),
        security=AUTH_REQUIRED,
        requestBody={"required": True, "content": {"application/json": {"schema": CentreOpenSchema}}},
    )
    @bp.response(200, CentreSchema)
    @bp.alt_response(400, schema=ApiErrorSchema, description="Missing, unknown or non-boolean field")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Centre not found")
    @bp.alt_response(409, schema=ApiErrorSchema, description="Centre is already closed, or already open")
    @require_actor(staff=True)
    def set_open(centre_id: int) -> dict[str, Any]:
        return service.set_open(centre_id, json_object(), changed_by=current_actor().username).to_dict()

    return bp
