"""Business rules for creating and changing cooling-space bookings.

The rules live here rather than in the routes so they can be tested without HTTP and reused by
any feature that books a place (for example, approving an AI-suggested allocation).

The central rule is that an active booking needs an open centre with a free place. Every path
that makes a booking take a place (creating it, moving it to another centre, or reactivating a
cancelled one) goes through :func:`_check_centre_can_take`, so the rule cannot be bypassed.

Known limitation: the capacity check and the save are separate steps. Two requests for the last
place arriving at the same moment could both pass the check. Preventing that needs a database
lock or constraint and is planned as separate work.

Implements user story US04b. :func:`book_approved_allocation` is the approval hook for US08d.
:func:`centre_availability` adds the availability view for US07b.
Every saved change is recorded in the audit trail in the same commit (US06b).

Centre closure change request (Sprint 2): :func:`set_centre_open` closes or reopens a centre.
It lives here, not in the centres slice, because closing changes bookings, and the bookings
slice already depends on centres (the reverse import would be circular). Closing moves the
centre's active bookings to ``needs_reassignment`` so they stop taking a place; staff list them
with :func:`list_bookings` and move each one with :func:`update_booking`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import ColumnElement, func, select

from heatshield_api.features import audit
from heatshield_api.features.bookings.models import CLIENT_STATUSES, STATUSES, Booking
from heatshield_api.features.centres import Centre
from heatshield_api.features.support_requests import SupportRequest
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import ConflictError, NotFoundError, ValidationError
from heatshield_api.shared.validation import MAX_ID, positive_int, reject_unknown_fields

#: Fields a client may send when creating a booking. Status is always set by the server.
CREATE_FIELDS = frozenset({"centre_id", "support_request_id"})
#: Fields a client may change. The support request is fixed once the booking exists.
UPDATE_FIELDS = frozenset({"centre_id", "status"})
#: Fields a client may send when opening or closing a centre.
CENTRE_FIELDS = frozenset({"is_open"})


def _existing_centre(centre_id: int) -> Centre:
    """Load a centre or fail.

    Raises:
        NotFoundError: No centre has this id.
    """
    centre = db.session.get(Centre, centre_id)
    if centre is None:
        raise NotFoundError("Centre not found")
    return centre


def _takes_a_place() -> ColumnElement[bool]:
    """The one rule for which bookings use up a place: only active ones (cancelled ones do not).

    Both the capacity check and the availability view use this, so they cannot disagree.
    """
    return Booking.status == "active"


def active_bookings_at(centre_id: int, *, excluding: int | None = None) -> int:
    """Count the places currently taken at a centre.

    Places are counted from active bookings each time rather than stored as a running total,
    so the figure cannot drift out of step with the bookings themselves.

    Args:
        centre_id: The centre to count.
        excluding: A booking id to leave out of the count, used when re-checking a booking
            that already exists so it does not count against itself.

    Returns:
        The number of active bookings at the centre.
    """
    query = select(func.count()).select_from(Booking).where(Booking.centre_id == centre_id, _takes_a_place())
    if excluding is not None:
        query = query.where(Booking.id != excluding)
    return db.session.scalar(query) or 0


def _check_centre_can_take(centre: Centre, *, excluding: int | None = None) -> None:
    """Make sure a centre can accept one more active booking.

    The closed check comes first so staff see the more useful reason when both apply.

    Args:
        centre: The centre that would receive the booking.
        excluding: A booking id to leave out of the capacity count.

    Raises:
        ConflictError: The centre is closed, or every place is already taken.
    """
    if not centre.is_open:
        raise ConflictError("Centre is closed")
    if active_bookings_at(centre.id, excluding=excluding) >= centre.capacity:
        raise ConflictError("Centre is full")


def _check_request_not_already_booked(support_request_id: int, *, excluding: int | None = None) -> None:
    """Make sure a support request has no other active booking.

    A request may hold at most one booking that is not cancelled. Cancelled bookings do not count,
    so a request whose booking was cancelled can be booked again. Any other status counts,
    including statuses added later (such as a booking flagged for reassignment when its centre
    closes), so staff move or cancel the existing booking rather than adding a second one. This
    runs before the centre checks, because choosing a different centre would not fix it.

    Known limitation: like the capacity check, this is a separate step from the save, so two
    requests arriving at the same moment could both pass. A database rule is planned (US10f).

    Args:
        support_request_id: The request that would receive an active booking.
        excluding: A booking id to leave out, used when re-checking a booking that already exists.

    Raises:
        ConflictError: The request already has an active booking. The message names it so staff
            know which booking to cancel first.
    """
    query = select(Booking.id).where(Booking.support_request_id == support_request_id, Booking.status != "cancelled")
    if excluding is not None:
        query = query.where(Booking.id != excluding)
    existing = db.session.scalar(query)
    if existing is not None:
        raise ConflictError(f"Support request already has an active booking (#{existing}); cancel it first")


def _check_request_not_completed(support_request_id: int) -> None:
    """Refuse a new or reactivated booking for a support request that is already completed.

    A finished request needs no place. Cancelling an existing booking is still allowed.

    Raises:
        ConflictError: The support request's status is ``completed``.
    """
    status = db.session.scalar(select(SupportRequest.status).where(SupportRequest.id == support_request_id))
    if status == "completed":
        raise ConflictError("Support request is completed, so it cannot be booked")


def centre_availability() -> list[dict[str, Any]]:
    """List every centre with its booked and remaining places and whether it can take a booking.

    Booked places are counted from active bookings in one grouped query. Centres with no active
    bookings do not appear in that query's result at all, so they are given 0 explicitly.
    Remaining places never go below 0, even if a centre's capacity is later lowered below the
    places already booked; such a centre is shown as full.

    ``can_book`` follows the same rule as :func:`_check_centre_can_take`: the centre must be open
    and have a free place. The view therefore never offers a centre the booking endpoint refuses.

    Implements user story US07b (acceptance criteria 1 and 2).

    Returns:
        One dictionary per centre, sorted by name, with the centre's own fields plus
        ``booked``, ``remaining`` and ``can_book``.
    """
    booked_query = select(Booking.centre_id, func.count()).where(_takes_a_place()).group_by(Booking.centre_id)
    booked_by_centre = {centre_id: count for centre_id, count in db.session.execute(booked_query)}
    centres = db.session.scalars(select(Centre).order_by(Centre.name)).all()

    rows = []
    for centre in centres:
        booked = booked_by_centre.get(centre.id, 0)
        remaining = max(centre.capacity - booked, 0)
        rows.append(
            {**centre.to_dict(), "booked": booked, "remaining": remaining, "can_book": centre.is_open and remaining > 0}
        )
    return rows


def get_booking(booking_id: int) -> Booking:
    """Load a booking by id.

    An id outside the range the database can store cannot exist, so it is reported as not
    found rather than passed to the database, where it would raise OverflowError.

    Raises:
        NotFoundError: No booking has this id.
    """
    if not 1 <= booking_id <= MAX_ID:
        raise NotFoundError("Booking not found")
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        raise NotFoundError("Booking not found")
    return booking


def create_booking(data: Mapping[str, Any], created_by: str) -> Booking:
    """Create an active booking after checking the input and the centre.

    Every check runs before anything is written, so a refused booking leaves the database
    unchanged. A ``pending`` support request moves to ``in_progress`` when it is booked (US07c).

    Args:
        data: The request body. Must contain ``centre_id`` and ``support_request_id`` and
            nothing else.
        created_by: Username of the staff member making the booking.

    Returns:
        The saved booking.

    Raises:
        ValidationError: A field is missing, unknown, or not a positive whole number.
        NotFoundError: The centre or the support request does not exist.
        ConflictError: The request is completed or already has an active booking, or the centre is
            closed or full.
    """
    reject_unknown_fields(data, CREATE_FIELDS)
    centre_id = positive_int(data.get("centre_id"), "centre_id")
    support_request_id = positive_int(data.get("support_request_id"), "support_request_id")
    centre = _existing_centre(centre_id)
    support_request = db.session.get(SupportRequest, support_request_id)
    if support_request is None:
        raise NotFoundError("Support request not found")
    _check_request_not_completed(support_request_id)
    _check_request_not_already_booked(support_request_id)
    _check_centre_can_take(centre)

    booking = Booking(
        centre_id=centre_id, support_request_id=support_request_id, status="active", created_by=created_by
    )
    db.session.add(booking)
    db.session.flush()  # assigns booking.id for the audit entry
    audit.record(actor=created_by, item_type="booking", item_id=booking.id, action="created", new=_audited(booking))
    # US07c: a booked request is being acted on. Saved and audited in the same commit as the booking,
    # so a refused or failed booking never leaves the request's status changed.
    if support_request.status == "pending":
        support_request.status = "in_progress"
        audit.record(
            actor=created_by,
            item_type="support_request",
            item_id=support_request.id,
            action="status_changed",
            old={"status": "pending"},
            new={"status": "in_progress"},
        )
    db.session.commit()
    return booking


def book_approved_allocation(*, centre_id: int, support_request_id: int, approved_by: str) -> Booking:
    """Reserve the place for an allocation that staff have just approved (US08d).

    An AI suggestion can name a centre long before staff approve it, and the centre may have
    filled or closed since. This re-checks the centre at the moment of approval by going through
    :func:`create_booking`, so approval follows exactly the same rules as ``POST /bookings``: it
    raises the same ``ConflictError`` ("Centre is full" or "Centre is closed"), which the shared
    error handler turns into the same 409 JSON response, and nothing is saved when it is refused.

    US08c's approve action must call this function rather than writing :class:`Booking` rows
    itself, and must apply its own changes (confirming the suggestion, the audit entry) only after
    this returns, so a refused approval leaves the suggestion pending.

    Args:
        centre_id: The centre named in the approved allocation.
        support_request_id: The request being allocated.
        approved_by: Username of the staff member approving it, stored as the booking's creator.

    Returns:
        The saved, active booking.

    Raises:
        ValidationError: An id is not a positive whole number.
        NotFoundError: The centre or the support request does not exist.
        ConflictError: The centre is closed or full now, whatever it was when suggested.
    """
    return create_booking({"centre_id": centre_id, "support_request_id": support_request_id}, created_by=approved_by)


def _audited(booking: Booking) -> dict[str, Any]:
    """The booking values the audit trail keeps before and after each change (US06b)."""
    return {"centre_id": booking.centre_id, "status": booking.status}


def _change_action(before: Mapping[str, Any], after: Mapping[str, Any]) -> str:
    """Name a booking change for the audit trail: cancelled, reactivated, reassigned or updated.

    A flagged booking (``needs_reassignment``) made active again counts as reassigned.
    """
    status_changed = before["status"] != after["status"]
    centre_changed = before["centre_id"] != after["centre_id"]
    if before["status"] == "needs_reassignment" and after["status"] == "active":
        return "reassigned"
    if status_changed and not centre_changed:
        return "cancelled" if after["status"] == "cancelled" else "reactivated"
    if centre_changed and not status_changed:
        return "reassigned"
    return "updated"


def update_booking(booking_id: int, data: Mapping[str, Any], *, changed_by: str) -> Booking:
    """Move a booking to another centre, change its status, or both.

    All changes are validated before any is applied, so a refused update leaves the booking
    exactly as it was. Cancelling is always allowed, even at a closed centre, so staff can
    release places when a centre shuts. The centre check runs only when the booking would
    newly take a place: moving an active booking, or reactivating a cancelled one.

    Args:
        booking_id: The booking to change.
        data: The request body. May contain ``centre_id`` and/or ``status``, and must not be
            empty.
        changed_by: Username of the staff member making the change, for the audit trail.

    Returns:
        The updated booking.

    Raises:
        NotFoundError: The booking or the new centre does not exist.
        ValidationError: The body is empty, has an unknown field, or has an invalid value.
        ConflictError: Reactivating is for a completed request or would give the request a second
            active booking, or the booking
            would take a place at a closed or full centre.
    """
    booking = get_booking(booking_id)
    if not data:
        raise ValidationError("A non-empty JSON object is required")
    reject_unknown_fields(data, UPDATE_FIELDS)

    # Work out the booking's state after the update, keeping current values for fields not sent.
    centre_id = booking.centre_id
    if "centre_id" in data:
        centre_id = _existing_centre(positive_int(data["centre_id"], "centre_id")).id
    status = booking.status
    if "status" in data:
        # needs_reassignment is set only by closing a centre, never by hand.
        if data["status"] not in CLIENT_STATUSES:
            raise ValidationError(f"status must be one of: {', '.join(CLIENT_STATUSES)}")
        status = data["status"]
    elif booking.status == "needs_reassignment" and "centre_id" in data:
        # Moving a flagged booking to a centre is how staff reassign it, so it becomes active.
        status = "active"

    # An active booking staying at its own centre already holds its place, so it is not re-checked.
    takes_new_place = status == "active" and (centre_id != booking.centre_id or booking.status != "active")
    if status == "active" and booking.status != "active":
        _check_request_not_completed(booking.support_request_id)
        _check_request_not_already_booked(booking.support_request_id, excluding=booking.id)
    if takes_new_place:
        _check_centre_can_take(_existing_centre(centre_id), excluding=booking.id)

    before = _audited(booking)
    booking.centre_id = centre_id
    booking.status = status
    after = _audited(booking)
    if after != before:  # an update that changes nothing is not a change worth auditing
        action = _change_action(before, after)
        audit.record(actor=changed_by, item_type="booking", item_id=booking.id, action=action, old=before, new=after)
    db.session.commit()
    return booking


#: Filters ``GET /bookings`` accepts as query parameters.
LIST_FILTERS = frozenset({"centre_id", "status", "support_request_id"})


def _id_filter(value: str, field: str) -> int:
    """Read a whole-number id from a query string, refusing text, zero, negatives and huge values."""
    if not value.isdigit():
        raise ValidationError(f"{field} must be a positive whole number")
    return positive_int(int(value), field)


def list_bookings(filters: Mapping[str, str]) -> list[Booking]:
    """List bookings, oldest first, optionally filtered by centre, status and support request.

    Args:
        filters: The query parameters. Any of ``centre_id``, ``status`` and ``support_request_id``.

    Returns:
        The matching bookings, ordered by id.

    Raises:
        ValidationError: An unknown filter, an id that is not a whole number from 1, or an
            unknown status.
    """
    reject_unknown_fields(filters, LIST_FILTERS)
    query = select(Booking).order_by(Booking.id)
    if "centre_id" in filters:
        query = query.where(Booking.centre_id == _id_filter(filters["centre_id"], "centre_id"))
    if "support_request_id" in filters:
        request_id = _id_filter(filters["support_request_id"], "support_request_id")
        query = query.where(Booking.support_request_id == request_id)
    status = filters.get("status")
    if status is not None:
        if status not in STATUSES:
            raise ValidationError(f"status must be one of: {', '.join(STATUSES)}")
        query = query.where(Booking.status == status)
    return list(db.session.scalars(query))


def set_centre_open(centre_id: int, data: Mapping[str, Any], *, changed_by: str) -> Centre:
    """Close or reopen a centre (centre closure change request).

    Closing flags every active booking at the centre as ``needs_reassignment``, so those people
    no longer hold a place there and staff can find and move them. Reopening only reopens the
    centre: flagged bookings stay flagged, because the people may already have been told to go
    elsewhere. Closing a closed centre, or reopening an open one, is refused (decision D9), so
    the screen can tell staff it had already happened.

    The centre change, each flagged booking and their audit entries are saved in one commit.

    Args:
        centre_id: The centre to change.
        data: The request body. Must be exactly ``{"is_open": true}`` or ``{"is_open": false}``.
        changed_by: Username of the staff member, for the audit trail.

    Returns:
        The centre after the change.

    Raises:
        NotFoundError: No centre has this id.
        ValidationError: ``is_open`` is missing or not true/false, or another field was sent.
        ConflictError: The centre is already closed (or already open). Nothing is changed.
    """
    if not 1 <= centre_id <= MAX_ID:
        raise NotFoundError("Centre not found")
    centre = _existing_centre(centre_id)
    reject_unknown_fields(data, CENTRE_FIELDS)
    is_open = data.get("is_open")
    if not isinstance(is_open, bool):
        raise ValidationError("is_open must be true or false")
    if is_open == centre.is_open:
        raise ConflictError("Centre is already open" if is_open else "Centre is already closed")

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
        active = select(Booking).where(Booking.centre_id == centre.id, Booking.status == "active").order_by(Booking.id)
        for booking in db.session.scalars(active):
            before = _audited(booking)
            booking.status = "needs_reassignment"
            audit.record(
                actor=changed_by,
                item_type="booking",
                item_id=booking.id,
                action="flagged_for_reassignment",
                old=before,
                new=_audited(booking),
            )
    db.session.commit()
    return centre
