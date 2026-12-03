"""Creating and reading AI triage suggestions (US08a, US08b).

:func:`create_suggestion` runs a triage adapter and stores the result as a *pending* suggestion.
It never touches the support request's confirmed fields or makes a booking.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import select

from heatshield_api.features import audit
from heatshield_api.features.bookings import active_bookings_at
from heatshield_api.features.centres import Centre
from heatshield_api.features.suggestions.models import STATUSES, Suggestion
from heatshield_api.features.suggestions.triage import CentreOption, MockTriageAdapter, TriageAdapter
from heatshield_api.features.support_requests import SupportRequest
from heatshield_api.shared.db import db
from heatshield_api.shared.errors import NotFoundError, ValidationError
from heatshield_api.shared.validation import positive_int, reject_unknown_fields

CREATE_FIELDS = frozenset({"support_request_id"})

logger = logging.getLogger(__name__)


def _centre_options() -> list[CentreOption]:
    """Every centre, with whether it can take a booking right now (open and not full)."""
    centres = db.session.scalars(select(Centre).order_by(Centre.name)).all()
    return [
        CentreOption(id=c.id, area=c.area,
                     can_book=c.is_open and active_bookings_at(c.id) < c.capacity)
        for c in centres
    ]


def create_suggestion(
    data: Mapping[str, Any], *, created_by: str, adapters: Sequence[TriageAdapter] = ()
) -> Suggestion:
    """Triage a support request and save the result as a pending suggestion.

    Adapters are tried in order and the first that returns a result is used; the mock adapter is
    always the last resort, so triage never fails for lack of a recording.

    Args:
        data: The request body, ``{"support_request_id": <id>}``.
        created_by: Username of the staff member who asked for triage.
        adapters: Adapters to try before the mock one, for example a recorded-output adapter.

    Returns:
        The saved, pending suggestion.

    Raises:
        ValidationError: The body is not exactly a positive ``support_request_id``.
        NotFoundError: The support request does not exist.
    """
    reject_unknown_fields(data, CREATE_FIELDS)
    request_id = positive_int(
        data.get("support_request_id"), "support_request_id")
    support_request = db.session.get(SupportRequest, request_id)
    if support_request is None:
        raise NotFoundError("Support request not found")

    centres = _centre_options()
    request_data = {"area": support_request.area,
                    "description": support_request.description}
    result = None
    for adapter in adapters:
        try:
            result = adapter.triage(request_data, centres)

        except OSError as error:
            logger.warning(
                "Triage adapter failed (%s); trying fallback.",
                type(error).__name__
            )
            continue

        if result is not None:
            break
    if result is None:
        result = MockTriageAdapter().triage(request_data, centres)

    suggestion = Suggestion(
        support_request_id=request_id,
        summary=result.summary,
        category=result.category,
        priority=result.priority,
        rationale=result.rationale,
        support_option=result.support_option,
        missing_fields=json.dumps(result.missing_fields),
        centre_id=result.centre_id,
        provenance=result.provenance,
        status="pending",
        created_by=created_by,
    )
    db.session.add(suggestion)
    db.session.flush()
    audit.record(
        actor=created_by,
        item_type="suggestion",
        item_id=suggestion.id,
        action="created",
        new={
            "category": suggestion.category,
            "priority": suggestion.priority,
            "centre_id": suggestion.centre_id,
            "provenance": suggestion.provenance,
        },
    )
    db.session.commit()
    return suggestion


def get_suggestion(suggestion_id: int) -> Suggestion:
    """Load a suggestion or raise ``NotFoundError``."""
    suggestion = db.session.get(Suggestion, suggestion_id)
    if suggestion is None:
        raise NotFoundError("Suggestion not found")
    return suggestion


def list_suggestions(*, status: str | None = None, support_request_id: int | None = None) -> list[Suggestion]:
    """List suggestions, oldest first, optionally only one status or one request's."""
    if status is not None and status not in STATUSES:
        raise ValidationError(f"status must be one of: {', '.join(STATUSES)}")
    query = select(Suggestion).order_by(Suggestion.id)
    if status is not None:
        query = query.where(Suggestion.status == status)
    if support_request_id is not None:
        query = query.where(
            Suggestion.support_request_id == support_request_id)
    return list(db.session.scalars(query))
