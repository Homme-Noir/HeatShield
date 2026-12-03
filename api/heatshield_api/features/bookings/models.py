"""Database model for cooling-space bookings.

A booking reserves one place at one cooling centre for one support request. Only active
bookings take up a place; cancelling a booking frees its place without deleting the record,
so the history of who was booked where is kept.

Implements part of user story US04b.
"""

from __future__ import annotations

from typing import Any, Final

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from heatshield_api.shared.db import db

#: Every status a booking can have. The database check constraint lists the same values.
STATUSES: Final = ("active", "cancelled")
#: Every status a booking can have. "needs_reassignment" is never set by staff: only closing the
#: booking's centre sets it, so it is kept out of :data:`STATUSES` (the ones staff may send).
ALL_STATUSES: Final = (*STATUSES, "needs_reassignment")


class Booking(db.Model):  # type: ignore[name-defined,misc]
    """One reserved place at a cooling centre.

    Attributes:
        id: Primary key.
        centre_id: The centre where the place is reserved.
        support_request_id: The support request the booking was made for.
        status: ``"active"`` while the place is held, ``"cancelled"`` once released, and
            ``"needs_reassignment"`` after its centre closes (no place held until staff move it).
        created_by: Username of the staff member who made the booking.
    """

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'cancelled', 'needs_reassignment')", name="ck_bookings_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Indexed because capacity checks count bookings per centre on every booking attempt.
    centre_id: Mapped[int] = mapped_column(ForeignKey("centres.id"), index=True)
    support_request_id: Mapped[int] = mapped_column(ForeignKey("support_requests.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    # 150 characters matches the longest username the API accepts (see shared/security.py).
    created_by: Mapped[str] = mapped_column(String(150))

    def to_dict(self) -> dict[str, Any]:
        """Return the booking as a JSON-ready dictionary for API responses."""
        return {
            "id": self.id,
            "centre_id": self.centre_id,
            "support_request_id": self.support_request_id,
            "status": self.status,
            "created_by": self.created_by,
        }
