"""Closing and reopening cooling centres (centre-closure change request, decisions D2 and D5).

Closing a centre flags its active bookings for reassignment in the same commit, so a centre is
never closed with bookings still holding places there. Reopening leaves those bookings flagged:
staff decide each one, by moving it to an open centre or cancelling it.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from heatshield_api.features import audit
from heatshield_api.features.centres.models import Centre
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import ConflictError, NotFoundError, ValidationError
from heatshield_api.shared.validation import MAX_ID, reject_unknown_fields

#: The only field a client may send when closing or reopening a centre.
OPEN_FIELDS = frozenset({"is_open"})


def get_centre(centre_id: int) -> Centre:
    """Load a centre, treating ids the database cannot store as not found.

    Raises:
        NotFoundError: No centre has this id.
    """
    centre = db.session.get(Centre, centre_id) if 1 <= centre_id <= MAX_ID else None
    if centre is None:
        raise NotFoundError("Centre not found")
    return centre


def set_open(centre_id: int, data: Mapping[str, Any], *, changed_by: str) -> Centre:
    """Close or reopen a centre and record who did it.

    Args:
        centre_id: The centre to change.
        data: The request body: exactly ``{"is_open": true}`` or ``{"is_open": false}``.
        changed_by: Username of the staff member, for the audit trail.

    Returns:
        The updated centre.

    Raises:
        NotFoundError: No centre has this id.
        ValidationError: The body is missing ``is_open``, has another field, or is not a boolean.
        ConflictError: The centre is already closed (or already open).
    """
    centre = get_centre(centre_id)
    reject_unknown_fields(data, OPEN_FIELDS)
    is_open = data.get("is_open")
    if not isinstance(is_open, bool):
        raise ValidationError("is_open must be true or false")
    if is_open == centre.is_open:
        raise ConflictError("Centre is already open" if is_open else "Centre is already closed")

    # Imported here because bookings imports centres; a top-level import would be circular.
    from heatshield_api.features import bookings

    centre.is_open = is_open
    audit.record(
        actor=changed_by,
        item_type="centre",
        item_id=centre.id,
        action="reopened" if is_open else "closed",
        old={"is_open": not is_open},
        new={"is_open": is_open},
    )
    if not is_open:
        bookings.flag_bookings_at_closed_centre(centre.id, closed_by=changed_by)
    db.session.commit()
    return centre
