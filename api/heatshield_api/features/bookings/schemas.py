"""How bookings look in API requests and replies, for the OpenAPI description at ``/docs``.

The service validates input itself (see ``service.py``), so these schemas describe the bodies
but are not used to reject requests.
"""

import marshmallow as ma

from heatshield_api.features.bookings.models import ALL_STATUSES, STATUSES


class BookingSchema(ma.Schema):
    """A booking as returned by the API."""

    id = ma.fields.Integer(required=True, metadata={"example": 1})
    centre_id = ma.fields.Integer(required=True, metadata={"example": 1})
    support_request_id = ma.fields.Integer(required=True, metadata={"example": 1})
    status = ma.fields.String(required=True, metadata={"enum": list(ALL_STATUSES), "example": "active"})
    created_by = ma.fields.String(required=True, metadata={"example": "sam"})


class BookingCreateSchema(ma.Schema):
    """Body for creating a booking. The booking always starts as active."""

    centre_id = ma.fields.Integer(required=True, metadata={"minimum": 1, "example": 1})
    support_request_id = ma.fields.Integer(required=True, metadata={"minimum": 1, "example": 1})


class BookingUpdateSchema(ma.Schema):
    """Body for changing a booking. Send at least one field."""

    centre_id = ma.fields.Integer(metadata={"minimum": 1, "description": "Move the booking to this centre."})
    status = ma.fields.String(metadata={"enum": list(STATUSES)})
