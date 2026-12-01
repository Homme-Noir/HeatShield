"""
HeatShield — Support Requests API
Author: Oluwakayode Falana
Student ID: 2525295
User Story: US04a
contribution: database model, for  routes.py, use flask API endpoint
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import CheckConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from heatshield_api.features.support_requests.emergency import EmergencyProtocol
from heatshield_api.shared.db import db


class SupportRequest(db.Model):  # type: ignore[name-defined,misc]
    """A fictional heatwave support request."""

    __tablename__ = "support_requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed')",
            name="ck_support_requests_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    requester_name: Mapped[str] = mapped_column(String(120))

    area: Mapped[str] = mapped_column(String(80))

    description: Mapped[str] = mapped_column(String(500))
    category: Mapped[str] = mapped_column(String(40), default="other")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False,
    )
    # US10e (Iwegbu Stephen): set from the description by refresh_emergency_flag(), never sent by clients.
    emergency_flag: Mapped[bool] = mapped_column(default=False, index=True)
    # JSON list of the configured terms found, for example ["collapsed"].
    emergency_terms: Mapped[str] = mapped_column(Text, default="[]")

    def emergency_state(self) -> dict[str, Any]:
        """The flag and the matched terms, as recorded in the audit trail (US10e)."""
        return {
            "emergency_flag": bool(self.emergency_flag),
            "emergency_terms": json.loads(self.emergency_terms or "[]"),
        }

    def refresh_emergency_flag(self, protocol: EmergencyProtocol) -> bool:
        """Re-check the description against the protocol (US10e). Returns True if the flag or terms changed."""
        before = self.emergency_state()
        found = protocol.find_terms(self.description)
        self.emergency_flag = bool(found)
        self.emergency_terms = json.dumps(found)
        return self.emergency_state() != before

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "requester_name": self.requester_name,
            "area": self.area,
            "description": self.description,
            "status": self.status,
            "category": self.category,
            "priority": self.priority,
            **self.emergency_state(),
        }
