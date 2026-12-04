"""Database model for cooling-space bookings.

A booking reserves one place at one cooling centre for one support request. Only active
bookings take up a place; cancelling a booking frees its place without deleting the record,
so the history of who was booked where is kept.

Implements part of user story US04b.
"""

from __future__ import annotations

from typing import Any, Final

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from heatshield_api.shared.db import db

#: Every status a booking can have. The database check constraint lists the same values.
#: ``needs_reassignment`` is set only by the server, when the booking's centre closes.
STATUSES: Final = ("active", "cancelled", "needs_reassignment")
#: Statuses staff may set through ``PATCH /bookings/<id>``.
CLIENT_STATUSES: Final = ("active", "cancelled")


class Booking(db.Model):  # type: ignore[name-defined,misc]
    """One reserved place at a cooling centre.

    Attributes:
        id: Primary key.
        centre_id: The centre where the place is reserved.
        support_request_id: The support request the booking was made for.
        status: ``"active"`` while the place is held, ``"cancelled"`` once released, or
            ``"needs_reassignment"`` when the centre closed and the person must be moved.
        created_by: Username of the staff member who made the booking.
    """

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'cancelled', 'needs_reassignment')", name="ck_bookings_status"),
        # US10f: one live (not cancelled) booking per support request, enforced by the database so two
        # requests at the same moment cannot both pass the service check. Capacity and closed centres
        # are enforced by triggers created in migration 9b3f1d6c2a47 (triggers cannot be declared here).
        Index(
            "ux_bookings_one_live_per_request",
            "support_request_id",
            unique=True,
            sqlite_where=text("status != 'cancelled'"),
        ),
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
