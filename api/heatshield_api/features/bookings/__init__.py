"""Cooling-space bookings: reserving places at cooling centres for support requests.

Other features should book places through :func:`create_booking` and :func:`update_booking`
rather than writing :class:`Booking` rows directly, so the open and capacity rules always apply.
An approved AI allocation (US08c) books through :func:`book_approved_allocation` (US08d).
"""

from heatshield_api.features.bookings.models import Booking
from heatshield_api.features.bookings.routes import create_blueprint
from heatshield_api.features.bookings.service import (
    active_bookings_at,
    book_approved_allocation,
    centre_availability,
    create_booking,
    get_booking,
    list_bookings,
    set_centre_open,
    update_booking,
)

__all__ = [
    "Booking",
    "active_bookings_at",
    "book_approved_allocation",
    "centre_availability",
    "create_blueprint",
    "create_booking",
    "get_booking",
    "list_bookings",
    "set_centre_open",
    "update_booking",
]
