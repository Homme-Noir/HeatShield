"""
HeatShield — US12c Age of unresolved requests
Author: Iwegbu Stephen
Student ID: 2528167
User Story: US12c (backend)

Works out how long each unresolved request has been waiting, so coordinators can see which ones
need follow-up. Agreed rules:
  - Unresolved means status "pending" or "in_progress".
  - Age is whole minutes from the recorded creation time to "now", rounded down.
  - No creation time (requests saved before US12c) or a creation time after "now" gives no age,
    with a short reason, rather than a misleading number.
  - Oldest first; requests with no age are listed last, by id.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from heatshield_api.features.support_requests.models import SupportRequest
from heatshield_api.shared.clock import as_utc

UNRESOLVED_STATUSES: Final = ("pending", "in_progress")
NOTE_MISSING: Final = "Creation time not recorded"
NOTE_FUTURE: Final = "Creation time is in the future"


def age_entry(record: SupportRequest, now: datetime) -> dict[str, Any]:
    """One request's age, with the fields the dashboard shows beside it."""
    created_at = as_utc(record.created_at)
    if created_at is None:
        minutes, note = None, NOTE_MISSING
    elif created_at > now:
        minutes, note = None, NOTE_FUTURE
    else:
        minutes, note = int((now - created_at).total_seconds() // 60), None
    return {
        "id": record.id,
        "area": record.area,
        "category": record.category,
        "priority": record.priority,
        "status": record.status,
        "emergency_flag": bool(record.emergency_flag),
        "created_at": record.created_at_iso(),
        "age_minutes": minutes,
        "age_note": note,
    }


def unresolved_ages(records: list[SupportRequest], now: datetime) -> list[dict[str, Any]]:
    """Ages of the unresolved requests among ``records``, oldest first and unknown ages last."""
    entries = [age_entry(r, now) for r in records if r.status in UNRESOLVED_STATUSES]
    return sorted(entries, key=lambda e: (e["age_minutes"] is None, -(e["age_minutes"] or 0), e["id"]))
