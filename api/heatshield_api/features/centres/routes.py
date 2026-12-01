"""HTTP routes for centres. The example of how a slice exposes (and documents) an endpoint."""

from __future__ import annotations

from typing import Any

from flask_smorest import Blueprint

from heatshield_api.features.centres.models import Centre
from heatshield_api.features.centres.schemas import CentreSchema
from heatshield_api.shared.db import db
from heatshield_api.shared.openapi import AUTH_REQUIRED, ApiErrorSchema
from heatshield_api.shared.security import require_actor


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

    return bp
