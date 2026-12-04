"""Calls from the centres pages to the API.

The closure calls (``set_open``, ``affected_bookings``) use endpoints proposed for the centre-closure
change request (API side owned by Stephen). ``availability`` uses ``GET /availability`` (US07b, PR #15).
"""

from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

from core import api

User = AbstractBaseUser | AnonymousUser


def list_centres(user: User) -> list[dict[str, Any]]:
    return api.call("GET", "/centres", user=user)


def availability(user: User) -> list[dict[str, Any]]:
    """Every centre with ``booked``, ``remaining`` and ``can_book`` (staff only)."""
    return api.call("GET", "/availability", user=user)


def set_open(user: User, centre_id: int, is_open: bool) -> dict[str, Any]:
    """Close or reopen a centre. Closing flags its active bookings as needing reassignment (API)."""
    return api.call("PATCH", f"/centres/{centre_id}", user=user, json={"is_open": is_open})


def affected_bookings(user: User, centre_id: int) -> list[dict[str, Any]]:
    """Bookings at a centre that still need reassignment after it closed."""
    return api.call("GET", "/bookings", user=user, params={"centre_id": centre_id, "status": "needs_reassignment"})


def reassign(user: User, booking_id: int, centre_id: int) -> dict[str, Any]:
    """Move one booking to another centre. The API re-checks the centre and makes the booking active."""
    return api.call("PATCH", f"/bookings/{booking_id}", user=user, json={"centre_id": centre_id})


def cancel_booking(user: User, booking_id: int) -> dict[str, Any]:
    return api.call("PATCH", f"/bookings/{booking_id}", user=user, json={"status": "cancelled"})
