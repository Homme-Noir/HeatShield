"""
HeatShield — Support Requests API
Author: Oluwakayode Falana
Student ID: 2525295
User Story: US04a
contribution: database model, for  routes.py, use flask API endpoint
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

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

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "requester_name": self.requester_name,
            "area": self.area,
            "description": self.description,
            "status": self.status,
            "category": self.category,
            "priority": self.priority,
        }
