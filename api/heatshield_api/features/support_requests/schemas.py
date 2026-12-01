"""How support requests look in API requests and replies, for the OpenAPI description.

The route functions still validate input themselves (with ``shared/validation.py``), so these
schemas describe the bodies for ``/docs`` but are not used to reject requests.
"""

import marshmallow as ma

STATUSES = ("pending", "in_progress", "completed")
#: Added by US05a. The routes validate against these same tuples.
CATEGORIES = ("welfare_check", "cooling_support", "other")
PRIORITIES = ("low", "medium", "high")


class SupportRequestSchema(ma.Schema):
    """A support request as returned by the API."""

    id = ma.fields.Integer(required=True, metadata={"example": 1})
    requester_name = ma.fields.String(required=True, metadata={"example": "Test Resident"})
    area = ma.fields.String(required=True, metadata={"example": "North"})
    description = ma.fields.String(required=True, metadata={"example": "Needs a cool place this afternoon"})
    status = ma.fields.String(required=True, metadata={"enum": list(STATUSES), "example": "pending"})
    category = ma.fields.String(required=True, metadata={"enum": list(CATEGORIES), "example": "other"})
    priority = ma.fields.String(required=True, metadata={"enum": list(PRIORITIES), "example": "medium"})
    # US10e: set by the API from the description. Clients cannot send these.
    emergency_flag = ma.fields.Boolean(
        required=True,
        metadata={"description": "True when the description contains a configured emergency term", "example": False},
    )
    emergency_terms = ma.fields.List(
        ma.fields.String(), required=True, metadata={"description": "The emergency terms found", "example": []}
    )


class EscalationSchema(ma.Schema):
    """The SIMULATED escalation steps for one request (US10e). Not medical advice."""

    support_request_id = ma.fields.Integer(required=True, metadata={"example": 1})
    emergency_flag = ma.fields.Boolean(required=True, metadata={"example": True})
    emergency_terms = ma.fields.List(ma.fields.String(), required=True, metadata={"example": ["collapsed"]})
    simulated = ma.fields.Boolean(required=True, metadata={"example": True})
    protocol_steps = ma.fields.List(
        ma.fields.String(),
        required=True,
        metadata={"description": "Configured steps when flagged, otherwise empty", "example": ["1. Stop triage"]},
    )


class SupportRequestCreateSchema(ma.Schema):
    """Body for creating a support request. Status always starts as pending."""

    requester_name = ma.fields.String(required=True, metadata={"maxLength": 120})
    area = ma.fields.String(required=True, metadata={"maxLength": 80})
    description = ma.fields.String(required=True, metadata={"maxLength": 500})
    category = ma.fields.String(metadata={"enum": list(CATEGORIES), "default": "other"})
    priority = ma.fields.String(metadata={"enum": list(PRIORITIES), "default": "medium"})


class SupportRequestUpdateSchema(ma.Schema):
    """Body for updating a support request. Send at least one field."""

    requester_name = ma.fields.String(metadata={"maxLength": 120})
    area = ma.fields.String(metadata={"maxLength": 80})
    description = ma.fields.String(metadata={"maxLength": 500})
    status = ma.fields.String(metadata={"enum": list(STATUSES)})


class RequestCountsSchema(ma.Schema):
    """Reply of ``GET /support-requests/counts`` (US07b). ``outstanding + completed == total``."""

    outstanding = ma.fields.Integer(required=True, metadata={"description": "pending or in_progress", "example": 7})
    completed = ma.fields.Integer(required=True, metadata={"example": 3})
    total = ma.fields.Integer(required=True, metadata={"example": 10})
