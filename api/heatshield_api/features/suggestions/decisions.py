"""Staff decisions on AI suggestions: approve, edit or reject (US08c).

Only these explicit staff actions change confirmed information. Each decision is all or nothing:
the request's category and priority, the suggestion's status, any booking, and the audit entries
are saved in one commit. If the booking is refused (the centre filled or closed since the
suggestion was made, US08d) or anything else fails, everything is rolled back and the suggestion
stays pending.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from heatshield_api.features import audit
from heatshield_api.features.bookings import Booking, book_approved_allocation
from heatshield_api.features.centres import Centre
from heatshield_api.features.suggestions.models import Suggestion
from heatshield_api.features.suggestions.service import get_suggestion
from heatshield_api.features.suggestions.triage import CATEGORIES, PRIORITIES
from heatshield_api.features.support_requests import SupportRequest
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import ConflictError, NotFoundError, ValidationError
from heatshield_api.shared.validation import optional_text, positive_int, reject_unknown_fields

EDIT_FIELDS = frozenset({"category", "priority", "centre_id"})
REJECT_FIELDS = frozenset({"reason"})


def _pending(suggestion_id: int) -> Suggestion:
    suggestion = get_suggestion(suggestion_id)
    if suggestion.status != "pending":
        raise ConflictError("Suggestion has already been decided")
    return suggestion


def _suggested(suggestion: Suggestion) -> dict[str, Any]:
    return {"category": suggestion.category, "priority": suggestion.priority, "centre_id": suggestion.centre_id}


def _mark_decided(suggestion: Suggestion, status: str, decided_by: str) -> None:
    suggestion.status = status
    suggestion.decided_by = decided_by
    suggestion.decided_at = datetime.now(timezone.utc)


def _confirm(suggestion: Suggestion, values: Mapping[str, Any], *, status: str, decided_by: str) -> Booking | None:
    """Confirm values on the request, record the decision, book any centre, and commit once."""
    support_request = db.session.get(SupportRequest, suggestion.support_request_id)
    if support_request is None:  # cannot happen while the foreign key holds
        raise NotFoundError("Support request not found")
    try:
        before = {"category": support_request.category, "priority": support_request.priority}
        support_request.category = values["category"]
        support_request.priority = values["priority"]
        _mark_decided(suggestion, status, decided_by)
        audit.record(
            actor=decided_by,
            item_type="suggestion",
            item_id=suggestion.id,
            action=status,
            old=_suggested(suggestion) if status == "edited" else None,
            new=dict(values),
        )
        audit.record(
            actor=decided_by,
            item_type="support_request",
            item_id=support_request.id,
            action="confirmed_from_suggestion",
            old=before,
            new={"category": values["category"], "priority": values["priority"]},
        )
        if values["centre_id"] is None:
            db.session.commit()
            return None
        # Re-checks the centre now (US08d) and commits the booking together with everything above.
        return book_approved_allocation(
            centre_id=values["centre_id"], support_request_id=support_request.id, approved_by=decided_by
        )
    except Exception:
        db.session.rollback()
        raise


def approve_suggestion(
    suggestion_id: int, data: Mapping[str, Any], *, decided_by: str
) -> tuple[Suggestion, Booking | None]:
    """Confirm the suggestion exactly as made, booking its centre if it names one.

    Raises:
        NotFoundError: No such suggestion.
        ValidationError: The body has any field (approve takes none).
        ConflictError: Already decided, or the suggested centre is now full or closed.
    """
    reject_unknown_fields(data, frozenset())
    suggestion = _pending(suggestion_id)
    booking = _confirm(suggestion, _suggested(suggestion), status="approved", decided_by=decided_by)
    return suggestion, booking


def edit_suggestion(
    suggestion_id: int, data: Mapping[str, Any], *, decided_by: str
) -> tuple[Suggestion, Booking | None]:
    """Confirm the suggestion with staff changes to its category, priority and/or centre.

    ``centre_id`` may be ``null`` to confirm without booking a place. The suggestion keeps the
    original AI values, so the audit entry shows what was suggested and what staff confirmed.

    Raises:
        NotFoundError: No such suggestion, or no such centre.
        ValidationError: The body is empty, has an unknown field or an invalid value.
        ConflictError: Already decided, or the chosen centre is full or closed.
    """
    if not data:
        raise ValidationError("A non-empty JSON object is required")
    reject_unknown_fields(data, EDIT_FIELDS)
    values = _suggested(get_suggestion(suggestion_id))
    if "category" in data:
        if data["category"] not in CATEGORIES:
            raise ValidationError(f"category must be one of: {', '.join(CATEGORIES)}")
        values["category"] = data["category"]
    if "priority" in data:
        if data["priority"] not in PRIORITIES:
            raise ValidationError(f"priority must be one of: {', '.join(PRIORITIES)}")
        values["priority"] = data["priority"]
    if "centre_id" in data:
        centre_id = None if data["centre_id"] is None else positive_int(data["centre_id"], "centre_id")
        if centre_id is not None and db.session.get(Centre, centre_id) is None:
            raise NotFoundError("Centre not found")
        values["centre_id"] = centre_id
    suggestion = _pending(suggestion_id)
    booking = _confirm(suggestion, values, status="edited", decided_by=decided_by)
    return suggestion, booking


def reject_suggestion(suggestion_id: int, data: Mapping[str, Any], *, decided_by: str) -> Suggestion:
    """Reject the suggestion. The request is not changed and nothing is booked.

    Raises:
        NotFoundError: No such suggestion.
        ValidationError: The body has a field other than an optional ``reason`` (300 characters at most).
        ConflictError: Already decided.
    """
    reject_unknown_fields(data, REJECT_FIELDS)
    reason = optional_text(data.get("reason"), "reason", 300)
    suggestion = _pending(suggestion_id)
    _mark_decided(suggestion, "rejected", decided_by)
    audit.record(
        actor=decided_by,
        item_type="suggestion",
        item_id=suggestion.id,
        action="rejected",
        new={"reason": reason} if reason else None,
    )
    db.session.commit()
    return suggestion
