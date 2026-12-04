"""Database model for AI triage suggestions (US08a, US08b) and the staff decision on them (US08c).

A suggestion is kept apart from the support request it is about: saving one never changes the
request's confirmed category, priority or status, and never books a place. Only a staff decision
(US08c) can turn a suggestion into confirmed information.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Final

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from heatshield_api.shared.db import db

#: Every status a suggestion can have. Only ``pending`` ones are waiting for a staff decision.
STATUSES: Final = ("pending", "approved", "edited", "rejected")
SOURCE_LABELS: Final = {
    "authored_fixture": "Authored fixture (mock adapter, not real AI output)",
    "recorded_ai_output": "Recorded AI output",
    "live_ai_output": "Live AI output (Groq)",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Suggestion(db.Model):  # type: ignore[name-defined,misc]
    """One AI triage suggestion for one support request, waiting for (or after) a staff decision."""

    __tablename__ = "suggestions"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'approved', 'edited', 'rejected')", name="ck_suggestions_status"),
        CheckConstraint(
            "provenance IN ('authored_fixture', 'recorded_ai_output', 'live_ai_output')",
            name="ck_suggestions_provenance",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    support_request_id: Mapped[int] = mapped_column(ForeignKey("support_requests.id"), index=True)
    summary: Mapped[str] = mapped_column(String(300))
    category: Mapped[str] = mapped_column(String(40))
    priority: Mapped[str] = mapped_column(String(20))
    rationale: Mapped[str] = mapped_column(String(500))
    support_option: Mapped[str] = mapped_column(String(120))
    # JSON list of field names, for example ["location"].
    missing_fields: Mapped[str] = mapped_column(Text, default="[]")
    # The suggested allocation, if any. Booked only when staff approve (US08c, US08d).
    centre_id: Mapped[int | None] = mapped_column(ForeignKey("centres.id"))
    provenance: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_by: Mapped[str] = mapped_column(String(150))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    # Set by the staff decision (US08c). Empty while pending.
    decided_by: Mapped[str | None] = mapped_column(String(150))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def to_dict(self) -> dict[str, Any]:
        """Return the suggestion as JSON-ready data, clearly labelled as AI-generated and non-authoritative."""
        return {
            "id": self.id,
            "support_request_id": self.support_request_id,
            "summary": self.summary,
            "category": self.category,
            "priority": self.priority,
            "priority_type": "operational",
            "rationale": self.rationale,
            "support_option": self.support_option,
            "missing_fields": json.loads(self.missing_fields),
            "centre_id": self.centre_id,
            "provenance": self.provenance,
            "source_label": SOURCE_LABELS[self.provenance],
            "ai_generated": True,
            "status": self.status,
            "created_by": self.created_by,
            "decided_by": self.decided_by,
            "decided_at": self._decided_at_iso(),
        }

    def _decided_at_iso(self) -> str | None:
        if self.decided_at is None:
            return None
        decided_at = self.decided_at
        if decided_at.tzinfo is None:  # SQLite returns naive datetimes; they were stored as UTC.
            decided_at = decided_at.replace(tzinfo=timezone.utc)
        return decided_at.isoformat()
