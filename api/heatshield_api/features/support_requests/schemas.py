"""How support requests look in API requests and replies, for the OpenAPI description.

The route functions still validate input themselves (with ``shared/validation.py``), so these
schemas describe the bodies for ``/docs`` but are not used to reject requests.
"""

import marshmallow as ma

STATUSES = ("pending", "in_progress", "completed")


class SupportRequestSchema(ma.Schema):
    """A support request as returned by the API."""

    id = ma.fields.Integer(required=True, metadata={"example": 1})
    requester_name = ma.fields.String(required=True, metadata={"example": "Test Resident"})
    area = ma.fields.String(required=True, metadata={"example": "North"})
    description = ma.fields.String(required=True, metadata={"example": "Needs a cool place this afternoon"})
    status = ma.fields.String(required=True, metadata={"enum": list(STATUSES), "example": "pending"})


class SupportRequestCreateSchema(ma.Schema):
    """Body for creating a support request. All fields are required; status always starts as pending."""

    requester_name = ma.fields.String(required=True, metadata={"maxLength": 120})
    area = ma.fields.String(required=True, metadata={"maxLength": 80})
    description = ma.fields.String(required=True, metadata={"maxLength": 500})


class SupportRequestUpdateSchema(ma.Schema):
    """Body for updating a support request. Send at least one field."""

    requester_name = ma.fields.String(metadata={"maxLength": 120})
    area = ma.fields.String(metadata={"maxLength": 80})
    description = ma.fields.String(metadata={"maxLength": 500})
    status = ma.fields.String(metadata={"enum": list(STATUSES)})
