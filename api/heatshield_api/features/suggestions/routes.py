"""HTTP endpoints for AI triage suggestions (US08a, US08b). Staff only.

``POST /suggestions`` runs triage for a request and stores a pending suggestion. If the app is
configured with ``HEATSHIELD_TRIAGE_RECORDINGS`` (a JSON file of saved AI outputs), recorded outputs
are used where they exist; otherwise the mock adapter answers.
"""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request
from flask.typing import ResponseReturnValue

from heatshield_api.features.suggestions import service
from heatshield_api.features.suggestions.triage import RecordedTriageAdapter, TriageAdapter
from heatshield_api.shared.errors import ValidationError
from heatshield_api.shared.http import json_object
from heatshield_api.shared.security import current_actor, require_actor


def _adapters() -> list[TriageAdapter]:
    path = current_app.config.get("HEATSHIELD_TRIAGE_RECORDINGS", "")
    return [RecordedTriageAdapter(path)] if path else []


def create_blueprint() -> Blueprint:
    """Build the blueprint with ``POST /suggestions``, ``GET /suggestions`` and ``GET /suggestions/<id>``."""
    bp = Blueprint("suggestions", __name__)

    @bp.post("/suggestions")
    @require_actor(staff=True)
    def create_suggestion() -> ResponseReturnValue:
        """Triage a request and store a pending suggestion. Responds 201."""
        suggestion = service.create_suggestion(json_object(), created_by=current_actor().username, adapters=_adapters())
        return jsonify(suggestion.to_dict()), 201

    @bp.get("/suggestions")
    @require_actor(staff=True)
    def list_suggestions() -> ResponseReturnValue:
        """List suggestions, optionally ``?status=pending`` and/or ``?support_request_id=<id>``."""
        raw_request_id = request.args.get("support_request_id")
        request_id = None
        if raw_request_id is not None:
            if not raw_request_id.isdigit() or int(raw_request_id) < 1:
                raise ValidationError("support_request_id must be a positive whole number")
            request_id = int(raw_request_id)
        suggestions = service.list_suggestions(status=request.args.get("status"), support_request_id=request_id)
        return jsonify([s.to_dict() for s in suggestions])

    @bp.get("/suggestions/<int:suggestion_id>")
    @require_actor(staff=True)
    def get_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Return one suggestion, or 404."""
        return jsonify(service.get_suggestion(suggestion_id).to_dict())

    return bp
