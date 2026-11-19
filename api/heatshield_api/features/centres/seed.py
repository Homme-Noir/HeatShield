"""Fictional centres for demos and tests. No real places."""

from __future__ import annotations

from typing import Final

from heatshield_api.features.centres.models import Centre
from heatshield_api.shared.db import db

CENTRES: Final = (
    {"name": "Riverside Community Hall", "area": "North", "capacity": 40, "is_open": True},
    {"name": "Elm Street Library", "area": "Central", "capacity": 15, "is_open": True},
    {"name": "Hillview Leisure Centre", "area": "South", "capacity": 60, "is_open": True},
    {"name": "Old Mill Youth Club", "area": "East", "capacity": 2, "is_open": True},
    {"name": "Station Road Chapel", "area": "West", "capacity": 25, "is_open": False},
)


def seed_centres() -> int:
    """Add any missing seed centres. Safe to run more than once. Returns how many were added."""
    existing = set(db.session.scalars(db.select(Centre.name)))
    new = [Centre(**data) for data in CENTRES if data["name"] not in existing]
    db.session.add_all(new)
    db.session.commit()
    return len(new)
