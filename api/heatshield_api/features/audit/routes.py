"""HTTP endpoint for reading the audit trail (US06b).

Entries are written by the features that make changes (see ``service.record``); this route only
reads them. Staff only, because the trail names who did what.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from heatshield_api.features.audit import service
from heatshield_api.features.audit.models import ITEM_TYPES
from heatshield_api.shared.errors import ValidationError
from heatshield_api.shared.security import require_actor
from heatshield_api.shared.validation import positive_int


def create_blueprint() -> Blueprint:
    """Build the blueprint with ``GET /audit?item_type=<type>&item_id=<id>``."""
    bp = Blueprint("audit", __name__)

    @bp.get("/audit")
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
