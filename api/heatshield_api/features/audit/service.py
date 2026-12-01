"""Recording and reading audit entries (US06b).

:func:`record` adds an entry to the current database session but does not commit. The feature
making the change commits once, so the change and its entry are saved together, and a change that
is refused or fails before its commit leaves no entry behind.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select

from heatshield_api.features.audit.models import ITEM_TYPES, AuditEntry
from heatshield_api.shared.db import db


def record(
    *,
    actor: str,
    item_type: str,
    item_id: int,
    action: str,
    old: Mapping[str, Any] | None = None,
    new: Mapping[str, Any] | None = None,
) -> AuditEntry:
    """Stage an audit entry to be saved with the caller's next commit.

    Args:
        actor: Username of the staff member making the change.
        item_type: One of :data:`ITEM_TYPES`.
        item_id: The id of the changed item.
        action: What happened, for example ``"created"`` or ``"status_changed"``.
        old: The relevant values before the change, or ``None`` for a creation.
        new: The relevant values after the change.

    Returns:
        The staged (not yet committed) entry.

    Raises:
        ValueError: ``item_type`` is not one of :data:`ITEM_TYPES` (a programming error).
    """
    if item_type not in ITEM_TYPES:
        raise ValueError(f"Unknown audit item type: {item_type}")
    entry = AuditEntry(
        actor=actor,
        item_type=item_type,
        item_id=item_id,
        action=action,
        old_value=None if old is None else json.dumps(dict(old), sort_keys=True),
        new_value=None if new is None else json.dumps(dict(new), sort_keys=True),
    )
    db.session.add(entry)
    return entry


def entries_for(item_type: str, item_id: int) -> list[AuditEntry]:
    """Return every entry for one item, oldest first (ties broken by the order they were saved)."""
    query = (
        select(AuditEntry)
        .where(AuditEntry.item_type == item_type, AuditEntry.item_id == item_id)
        .order_by(AuditEntry.created_at, AuditEntry.id)
    )
    return list(db.session.scalars(query))
