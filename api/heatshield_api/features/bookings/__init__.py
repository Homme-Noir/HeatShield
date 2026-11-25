"""Cooling-space bookings: reserving places at cooling centres for support requests.

Other features should book places through :func:`create_booking` and :func:`update_booking`
rather than writing :class:`Booking` rows directly, so the open and capacity rules always apply.
"""

from heatshield_api.features.bookings.models import Booking
from heatshield_api.features.bookings.routes import create_blueprint
from heatshield_api.features.bookings.service import centre_availability, create_booking, get_booking, update_booking

__all__ = ["Booking", "centre_availability", "create_blueprint", "create_booking", "get_booking", "update_booking"]
