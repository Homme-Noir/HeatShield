"""HTTP endpoint for reading the audit trail (US06b).

Entries are written by the features that make changes (see ``service.record``); this route only
reads them. Staff only, because the trail names who did what.
"""

from __future__ import annotations

from flask import jsonify, request
from flask.typing import ResponseReturnValue
from flask_smorest import Blueprint

from heatshield_api.features.audit import service
from heatshield_api.features.audit.models import ITEM_TYPES
from heatshield_api.features.audit.schemas import AuditEntrySchema
from heatshield_api.shared.errors import ValidationError
from heatshield_api.shared.openapi import AUTH_REQUIRED, ApiErrorSchema
from heatshield_api.shared.security import require_actor
from heatshield_api.shared.validation import positive_int


def create_blueprint() -> Blueprint:
    """Build the blueprint with ``GET /audit?item_type=<type>&item_id=<id>``."""
    bp = Blueprint("audit", __name__, description="Audit trail of bookings and request status changes")

    @bp.get("/audit")
    @bp.doc(summary="List one item's changes, oldest first", security=AUTH_REQUIRED)
    @bp.alt_response(200, schema=AuditEntrySchema(many=True), description="Audit entries for the item, oldest first")
    @bp.alt_response(400, schema=ApiErrorSchema, description="Unknown item_type or invalid item_id")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @require_actor(staff=True)
    def list_audit_entries() -> ResponseReturnValue:
        """List one item's changes, oldest first."""
        item_type = request.args.get("item_type", "")
        if item_type not in ITEM_TYPES:
            raise ValidationError(f"item_type must be one of: {', '.join(ITEM_TYPES)}")
        raw_id = request.args.get("item_id", "")
        item_id = positive_int(int(raw_id) if raw_id.isdigit() else raw_id, "item_id")
        return jsonify([entry.to_dict() for entry in service.entries_for(item_type, item_id)])

    return bp
