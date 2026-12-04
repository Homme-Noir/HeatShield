"""Database model for the audit trail (US06b).

One row per change: who made it, which item, what kind of change, the values before and after,
and when. Rows are only ever added, never changed or deleted.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Final

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from heatshield_api.shared.db import db

#: Kinds of item the trail records. The database check constraint lists the same values.
ITEM_TYPES: Final = ("booking", "support_request", "suggestion", "centre")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AuditEntry(db.Model):  # type: ignore[name-defined,misc]
    """One recorded change to a booking, a support request, an AI suggestion or a centre."""

    __tablename__ = "audit_entries"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('booking', 'support_request', 'suggestion', 'centre')", name="ck_audit_entries_item_type"
        ),
        Index("ix_audit_entries_item", "item_type", "item_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # 150 characters matches the longest username the API accepts (see shared/security.py).
    actor: Mapped[str] = mapped_column(String(150))
    item_type: Mapped[str] = mapped_column(String(30))
    item_id: Mapped[int]
    action: Mapped[str] = mapped_column(String(30))
    # JSON text, or NULL when there is no "before" (creation) or "after".
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    def to_dict(self) -> dict[str, Any]:
        """Return the entry as a JSON-ready dictionary, with the old and new values decoded."""
        created_at = self.created_at
        if created_at.tzinfo is None:  # SQLite returns naive datetimes; they were stored as UTC.
            created_at = created_at.replace(tzinfo=timezone.utc)
        return {
            "id": self.id,
            "actor": self.actor,
            "item_type": self.item_type,
            "item_id": self.item_id,
            "action": self.action,
            "old_value": None if self.old_value is None else json.loads(self.old_value),
            "new_value": None if self.new_value is None else json.loads(self.new_value),
            "created_at": created_at.isoformat(),
        }
