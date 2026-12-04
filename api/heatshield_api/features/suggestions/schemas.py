"""Request and response shapes for AI suggestions, used to document the API (US05b).

The routes still read and validate request bodies themselves; these schemas describe them, with
examples, so the OpenAPI description shows what to send and what comes back.
"""

import marshmallow as ma

from heatshield_api.features.suggestions.models import SOURCE_LABELS, STATUSES
from heatshield_api.features.suggestions.triage import CATEGORIES, PRIORITIES


class SuggestionSchema(ma.Schema):
    """A stored AI triage suggestion. Always labelled AI-generated; never confirmed until staff decide."""

    id = ma.fields.Integer(required=True, metadata={"example": 1})
    support_request_id = ma.fields.Integer(required=True, metadata={"example": 1})
    summary = ma.fields.String(
        required=True, metadata={"example": "Older resident without cooling needs a place today"}
    )
    category = ma.fields.String(required=True, metadata={"enum": list(CATEGORIES), "example": "welfare_check"})
    priority = ma.fields.String(required=True, metadata={"enum": list(PRIORITIES), "example": "medium"})
    priority_type = ma.fields.String(required=True, metadata={"enum": ["operational"], "example": "operational"})
    rationale = ma.fields.String(
        required=True, metadata={"example": "Mentions no air conditioning and an older resident"}
    )
    support_option = ma.fields.String(required=True, metadata={"example": "Offer a place at a cooling centre"})
    missing_fields = ma.fields.List(ma.fields.String(), required=True, metadata={"example": []})
    centre_id = ma.fields.Integer(required=True, allow_none=True, metadata={"example": 1})
    provenance = ma.fields.String(required=True, metadata={"enum": list(SOURCE_LABELS), "example": "authored_fixture"})
    source_label = ma.fields.String(
        required=True, metadata={"example": "Authored fixture (mock adapter, not real AI output)"}
    )
    ai_generated = ma.fields.Boolean(required=True, metadata={"example": True})
    status = ma.fields.String(required=True, metadata={"enum": list(STATUSES), "example": "pending"})
    created_by = ma.fields.String(required=True, metadata={"example": "sam"})
    decided_by = ma.fields.String(required=True, allow_none=True, metadata={"example": None})
    decided_at = ma.fields.String(required=True, allow_none=True, metadata={"example": None})


class SuggestionDecisionSchema(SuggestionSchema):
    """A decided suggestion, with the booking it made (or null)."""

    status = ma.fields.String(required=True, metadata={"enum": list(STATUSES), "example": "approved"})
    decided_by = ma.fields.String(required=True, allow_none=True, metadata={"example": "sam"})
    decided_at = ma.fields.String(required=True, allow_none=True, metadata={"example": "2026-12-04T10:00:00+00:00"})
    booking = ma.fields.Dict(
        required=True,
        allow_none=True,
        metadata={
            "description": "The booking made, or null (rejected, or no centre chosen)",
            "example": {"id": 1, "centre_id": 1, "support_request_id": 1, "status": "active", "created_by": "sam"},
        },
    )


class SuggestionCreateSchema(ma.Schema):
    """Body for asking the AI to triage a request."""

    support_request_id = ma.fields.Integer(required=True, metadata={"minimum": 1, "example": 1})


class SuggestionEditSchema(ma.Schema):
    """Body for approving with changes. Send at least one field; centre_id null means no booking."""

    category = ma.fields.String(metadata={"enum": list(CATEGORIES), "example": "cooling_support"})
    priority = ma.fields.String(metadata={"enum": list(PRIORITIES), "example": "high"})
    centre_id = ma.fields.Integer(allow_none=True, metadata={"minimum": 1, "example": 1})


class SuggestionRejectSchema(ma.Schema):
    """Optional body for rejecting. The support request is left unchanged."""

    reason = ma.fields.String(metadata={"maxLength": 300, "example": "Wrong area: the resident is in South"})


#: Approving needs no body: send nothing or an empty object.
APPROVE_BODY = {
    "required": False,
    "content": {"application/json": {"schema": {"type": "object", "additionalProperties": False}, "example": {}}},
}


def body(schema: type[ma.Schema], *, required: bool = True) -> dict:
    """An OpenAPI requestBody for a JSON body described by ``schema``."""
    return {"required": required, "content": {"application/json": {"schema": schema}}}
