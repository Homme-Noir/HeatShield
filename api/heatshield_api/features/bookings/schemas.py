"""How bookings look in API requests and replies, for the OpenAPI description at ``/docs``.

The service validates input itself (see ``service.py``), so these schemas describe the bodies
but are not used to reject requests.
"""

import marshmallow as ma

from heatshield_api.features.bookings.models import CLIENT_STATUSES, STATUSES


class BookingSchema(ma.Schema):
    """A booking as returned by the API."""

    id = ma.fields.Integer(required=True, metadata={"example": 1})
    centre_id = ma.fields.Integer(required=True, metadata={"example": 1})
    support_request_id = ma.fields.Integer(required=True, metadata={"example": 1})
    status = ma.fields.String(required=True, metadata={"enum": list(STATUSES), "example": "active"})
    created_by = ma.fields.String(required=True, metadata={"example": "sam"})


class BookingCreateSchema(ma.Schema):
    """Body for creating a booking. The booking always starts as active."""

    centre_id = ma.fields.Integer(required=True, metadata={"minimum": 1, "example": 1})
    support_request_id = ma.fields.Integer(required=True, metadata={"minimum": 1, "example": 1})


class BookingUpdateSchema(ma.Schema):
    """Body for changing a booking. Send at least one field."""

<<<<<<< HEAD
    centre_id = ma.fields.Integer(
        metadata={
            "minimum": 1,
            "description": "Move the booking to this centre. A needs_reassignment booking becomes active.",
        }
    )
    status = ma.fields.String(metadata={"enum": list(CLIENT_STATUSES)})


class CentreOpenSchema(ma.Schema):
    """Body for closing or reopening a centre."""

    is_open = ma.fields.Boolean(required=True, metadata={"example": False})
=======
    centre_id = ma.fields.Integer(metadata={"minimum": 1, "description": "Move the booking to this centre."})
    status = ma.fields.String(metadata={"enum": list(STATUSES)})


class CentreAvailabilitySchema(ma.Schema):
    """One centre in ``GET /availability`` (US07b): the centre's own fields plus its places."""

    id = ma.fields.Integer(required=True, metadata={"example": 1})
    name = ma.fields.String(required=True, metadata={"example": "Riverside Community Hall"})
    area = ma.fields.String(required=True, metadata={"example": "North"})
    capacity = ma.fields.Integer(required=True, metadata={"example": 40})
    is_open = ma.fields.Boolean(required=True)
    booked = ma.fields.Integer(required=True, metadata={"description": "Active bookings", "example": 12})
    remaining = ma.fields.Integer(required=True, metadata={"description": "Never below 0", "example": 28})
    can_book = ma.fields.Boolean(required=True, metadata={"description": "Open and has a free place"})
>>>>>>> origin/feature/us07c-dashboard-actions
