"""HTTP endpoints for AI triage suggestions (US08a, US08b) and staff decisions on them (US08c). Staff only.

``POST /suggestions`` runs triage for a request and stores a pending suggestion. If the app is
configured with ``HEATSHIELD_TRIAGE_RECORDINGS`` (a JSON file of saved AI outputs), recorded outputs
are used where they exist; otherwise the mock adapter answers.
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, current_app, jsonify, request
from flask.typing import ResponseReturnValue

from heatshield_api.features.bookings import Booking
from heatshield_api.features.suggestions import decisions, service
from heatshield_api.features.suggestions.models import Suggestion
from heatshield_api.features.suggestions.triage import RecordedTriageAdapter, TriageAdapter
from heatshield_api.shared.errors import ValidationError
from heatshield_api.shared.http import json_object
from heatshield_api.shared.security import current_actor, require_actor


def _optional_json_object() -> dict[str, Any]:
    """The JSON object body, or ``{}`` when no body was sent (approve and reject need none)."""
    if not request.get_data():
        return {}
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("JSON object body required")
    return data


def _decided(suggestion: Suggestion, booking: Booking | None) -> ResponseReturnValue:
    return jsonify({**suggestion.to_dict(), "booking": None if booking is None else booking.to_dict()})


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

    # US08c: the staff decision. Each responds 200 with the decided suggestion and any booking made.

    @bp.post("/suggestions/<int:suggestion_id>/approve")
    @require_actor(staff=True)
    def approve_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Confirm the suggestion as made and book its centre (re-checked now). 409 if the centre is full or closed."""
        suggestion, booking = decisions.approve_suggestion(
            suggestion_id, _optional_json_object(), decided_by=current_actor().username
        )
        return _decided(suggestion, booking)

    @bp.post("/suggestions/<int:suggestion_id>/edit")
    @require_actor(staff=True)
    def edit_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Confirm the suggestion with changed ``category``, ``priority`` and/or ``centre_id``."""
        suggestion, booking = decisions.edit_suggestion(
            suggestion_id, json_object(), decided_by=current_actor().username
        )
        return _decided(suggestion, booking)

    @bp.post("/suggestions/<int:suggestion_id>/reject")
    @require_actor(staff=True)
    def reject_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Reject the suggestion, with an optional ``reason``. The request is left unchanged."""
        suggestion = decisions.reject_suggestion(
            suggestion_id, _optional_json_object(), decided_by=current_actor().username
        )
        return _decided(suggestion, None)

    return bp
