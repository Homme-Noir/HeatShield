from __future__ import annotations

from typing import Any

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from heatshield_api.shared.db import db


class Centre(db.Model):  # type: ignore[name-defined,misc]
    """A fictional cooling centre. Staff can close and reopen it (centre-closure change request)."""

    __tablename__ = "centres"
    __table_args__ = (CheckConstraint("capacity >= 0", name="ck_centres_capacity_non_negative"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    area: Mapped[str] = mapped_column(String(80))
    capacity: Mapped[int]
    is_open: Mapped[bool] = mapped_column(default=True)

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "area": self.area, "capacity": self.capacity, "is_open": self.is_open}
