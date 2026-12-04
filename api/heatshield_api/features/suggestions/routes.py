"""HTTP endpoints for AI triage suggestions (US08a, US08b) and staff decisions on them (US08c). Staff only.

``POST /suggestions`` runs triage for a request and stores a pending suggestion. If the app is
configured with ``HEATSHIELD_TRIAGE_RECORDINGS`` (a JSON file of saved AI outputs), recorded outputs
are used where they exist; otherwise the mock adapter answers.
"""

from __future__ import annotations

from json import JSONDecodeError
from typing import Any

from flask import current_app, jsonify, request
from flask.typing import ResponseReturnValue
from flask_smorest import Blueprint

from heatshield_api.features.bookings import Booking
from heatshield_api.features.suggestions import decisions, service
from heatshield_api.features.suggestions.live import GroqTriageAdapter
from heatshield_api.features.suggestions.models import Suggestion
from heatshield_api.features.suggestions.schemas import (
    APPROVE_BODY,
    SuggestionCreateSchema,
    SuggestionDecisionSchema,
    SuggestionEditSchema,
    SuggestionRejectSchema,
    SuggestionSchema,
    body,
)
from heatshield_api.features.suggestions.triage import (
    RecordedTriageAdapter,
    RecordingValidationError,
    TriageAdapter,
)
from heatshield_api.shared.errors import ValidationError
from heatshield_api.shared.http import json_object
from heatshield_api.shared.openapi import AUTH_REQUIRED, ApiErrorSchema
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
    """Load the configured adapter or allow the mock fallback."""
    if current_app.config.get("HEATSHIELD_LIVE_AI_ENABLED", False):
        if not current_app.config.get("HEATSHIELD_FICTIONAL_DEMO", False):
            return []

        api_key = current_app.config.get("HEATSHIELD_LIVE_AI_API_KEY", "")
        model = current_app.config.get("HEATSHIELD_LIVE_AI_MODEL", "")

        if not api_key or not model:
            return []

        return [
            GroqTriageAdapter(
                api_key=api_key,
                model=model,
                timeout=current_app.config.get("HEATSHIELD_LIVE_AI_TIMEOUT", 10),
            )
        ]

    path = current_app.config.get("HEATSHIELD_TRIAGE_RECORDINGS", "")

    if not path:
        return []

    try:
        return [RecordedTriageAdapter(path)]
    except (OSError, UnicodeDecodeError, JSONDecodeError, RecordingValidationError) as error:
        current_app.logger.warning(
            "Triage recording unavailable or invalid (%s); using mock adapter.",
            type(error).__name__,
        )
        return []


def create_blueprint() -> Blueprint:
    """Build the blueprint with ``POST /suggestions``, ``GET /suggestions`` and ``GET /suggestions/<id>``."""
    bp = Blueprint("suggestions", __name__, description="AI triage suggestions and staff decisions")

    @bp.post("/suggestions")
    @bp.doc(
        summary="Triage a request and store a pending suggestion",
        security=AUTH_REQUIRED,
        requestBody=body(SuggestionCreateSchema),
    )
    @bp.alt_response(201, schema=SuggestionSchema, description="The new pending suggestion")
    @bp.alt_response(400, schema=ApiErrorSchema, description="Invalid, missing or unknown fields")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Support request not found")
    @require_actor(staff=True)
    def create_suggestion() -> ResponseReturnValue:
        """Triage a request and store a pending suggestion. Responds 201."""
        suggestion = service.create_suggestion(json_object(), created_by=current_actor().username, adapters=_adapters())
        return jsonify(suggestion.to_dict()), 201

    @bp.get("/suggestions")
    @bp.doc(summary="List suggestions, optionally by status or support request", security=AUTH_REQUIRED)
    @bp.alt_response(200, schema=SuggestionSchema(many=True), description="Matching suggestions")
    @bp.alt_response(400, schema=ApiErrorSchema, description="Invalid filter value")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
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
    @bp.doc(summary="Get one suggestion", security=AUTH_REQUIRED)
    @bp.alt_response(200, schema=SuggestionSchema, description="The suggestion")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Suggestion not found")
    @require_actor(staff=True)
    def get_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Return one suggestion, or 404."""
        return jsonify(service.get_suggestion(suggestion_id).to_dict())

    # US08c: the staff decision. Each responds 200 with the decided suggestion and any booking made.

    @bp.post("/suggestions/<int:suggestion_id>/approve")
    @bp.doc(summary="Approve a suggestion and book its centre", security=AUTH_REQUIRED, requestBody=APPROVE_BODY)
    @bp.alt_response(200, schema=SuggestionDecisionSchema, description="The decided suggestion and the booking made")
    @bp.alt_response(400, schema=ApiErrorSchema, description="Body is not a JSON object")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Suggestion not found")
    @bp.alt_response(409, schema=ApiErrorSchema, description="Already decided, or the centre is closed or full")
    @require_actor(staff=True)
    def approve_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Confirm the suggestion as made and book its centre (re-checked now). 409 if the centre is full or closed."""
        suggestion, booking = decisions.approve_suggestion(
            suggestion_id, _optional_json_object(), decided_by=current_actor().username
        )
        return _decided(suggestion, booking)

    @bp.post("/suggestions/<int:suggestion_id>/edit")
    @bp.doc(summary="Approve a suggestion with changes", security=AUTH_REQUIRED, requestBody=body(SuggestionEditSchema))
    @bp.alt_response(200, schema=SuggestionDecisionSchema, description="The decided suggestion and any booking made")
    @bp.alt_response(400, schema=ApiErrorSchema, description="Invalid, missing or unknown fields")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Suggestion or centre not found")
    @bp.alt_response(409, schema=ApiErrorSchema, description="Already decided, or the centre is closed or full")
    @require_actor(staff=True)
    def edit_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Confirm the suggestion with changed ``category``, ``priority`` and/or ``centre_id``."""
        suggestion, booking = decisions.edit_suggestion(
            suggestion_id, json_object(), decided_by=current_actor().username
        )
        return _decided(suggestion, booking)

    @bp.post("/suggestions/<int:suggestion_id>/reject")
    @bp.doc(
        summary="Reject a suggestion",
        security=AUTH_REQUIRED,
        requestBody=body(SuggestionRejectSchema, required=False),
    )
    @bp.alt_response(200, schema=SuggestionDecisionSchema, description="The rejected suggestion, with booking null")
    @bp.alt_response(400, schema=ApiErrorSchema, description="Body is not a JSON object")
    @bp.alt_response(401, schema=ApiErrorSchema, description="Missing or invalid service token or actor headers")
    @bp.alt_response(403, schema=ApiErrorSchema, description="Caller is not staff")
    @bp.alt_response(404, schema=ApiErrorSchema, description="Suggestion not found")
    @bp.alt_response(409, schema=ApiErrorSchema, description="Already decided")
    @require_actor(staff=True)
    def reject_suggestion(suggestion_id: int) -> ResponseReturnValue:
        """Reject the suggestion, with an optional ``reason``. The request is left unchanged."""
        suggestion = decisions.reject_suggestion(
            suggestion_id, _optional_json_object(), decided_by=current_actor().username
        )
        return _decided(suggestion, None)

    return bp
