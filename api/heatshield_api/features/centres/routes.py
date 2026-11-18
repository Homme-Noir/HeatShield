"""HTTP routes for centres. The example of how a slice exposes an endpoint."""

from __future__ import annotations

from flask import Blueprint, jsonify
from flask.typing import ResponseReturnValue

from heatshield_api.features.centres.models import Centre
from heatshield_api.shared.db import db
from heatshield_api.shared.security import require_actor


def create_blueprint() -> Blueprint:
    bp = Blueprint("centres", __name__)

    @bp.get("/centres")
    @require_actor()
    def list_centres() -> ResponseReturnValue:
        centres = db.session.scalars(db.select(Centre).order_by(Centre.name)).all()
        return jsonify([c.to_dict() for c in centres])

    return bp
