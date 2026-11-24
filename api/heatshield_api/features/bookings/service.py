"""US04b booking rules, kept free of HTTP so routes, US08d (approval) and US10f (safeguards) share them.

Capacity and closed-centre checks (US04b criteria 3 and 4) belong in `create_booking` and in the
centre change in `update_booking`, so every way of booking goes through the same rule.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from heatshield_api.features.bookings.models import STATUSES, Booking
from heatshield_api.features.centres import Centre
from heatshield_api.features.support_requests import SupportRequest
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import NotFoundError, ValidationError

CREATE_FIELDS = frozenset({"centre_id", "support_request_id"})
UPDATE_FIELDS = frozenset({"centre_id", "status"})


def positive_id(value: object, field: str) -> int:
    """A JSON whole number of 1 or more. Rejects text ("2"), decimals and true/false."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError(f"{field} must be a positive whole number")
    return value


def _reject_unknown_fields(data: Iterable[str], allowed: frozenset[str]) -> None:
    for field in data:
        if field not in allowed:
            raise ValidationError(f"Unknown field: {field}")


def _existing_centre(centre_id: int) -> Centre:
    centre = db.session.get(Centre, centre_id)
    if centre is None:
        raise NotFoundError("Centre not found")
    return centre


def get_booking(booking_id: int) -> Booking:
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


def create_booking(data: Mapping[str, Any], created_by: str) -> Booking:
    """Validate everything first, then save. Nothing is written if any check fails."""
    _reject_unknown_fields(data, CREATE_FIELDS)
    centre_id = positive_id(data.get("centre_id"), "centre_id")
    support_request_id = positive_id(data.get("support_request_id"), "support_request_id")
    _existing_centre(centre_id)
    if db.session.get(SupportRequest, support_request_id) is None:
        raise NotFoundError("Support request not found")

    booking = Booking(
        centre_id=centre_id, support_request_id=support_request_id, status="active", created_by=created_by
    )
    db.session.add(booking)
    db.session.commit()
    return booking


def update_booking(booking_id: int, data: Mapping[str, Any]) -> Booking:
    """Move a booking to another centre and/or change its status. All changes are checked before any is applied."""
    booking = get_booking(booking_id)
    if not data:
        raise ValidationError("A non-empty JSON object is required")
    _reject_unknown_fields(data, UPDATE_FIELDS)

    changes: dict[str, Any] = {}
    if "centre_id" in data:
        changes["centre_id"] = _existing_centre(positive_id(data["centre_id"], "centre_id")).id
    if "status" in data:
        if data["status"] not in STATUSES:
            raise ValidationError(f"status must be one of: {', '.join(STATUSES)}")
        changes["status"] = data["status"]

    for field, value in changes.items():
        setattr(booking, field, value)
    db.session.commit()
    return booking
