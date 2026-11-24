"""US04b: a cooling-space booking. One booking holds one place at one centre for one support request."""

from __future__ import annotations

from typing import Any, Final

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from heatshield_api.shared.db import db

STATUSES: Final = ("active", "cancelled")


class Booking(db.Model):  # type: ignore[name-defined,misc]
    """Only `active` bookings take up a place. Cancelling frees it."""

    __tablename__ = "bookings"
    __table_args__ = (CheckConstraint("status IN ('active', 'cancelled')", name="ck_bookings_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    centre_id: Mapped[int] = mapped_column(ForeignKey("centres.id"), index=True)
    support_request_id: Mapped[int] = mapped_column(ForeignKey("support_requests.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_by: Mapped[str] = mapped_column(String(150))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "centre_id": self.centre_id,
            "support_request_id": self.support_request_id,
            "status": self.status,
            "created_by": self.created_by,
        }
