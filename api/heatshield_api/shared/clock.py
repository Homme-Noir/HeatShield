"""One place to read the current time (US12c, Iwegbu Stephen).

Request ages and creation times all come from ``utc_now()``, so they share one time basis. Tests
set ``app.config["HEATSHIELD_CLOCK"]`` to a function returning a fixed time, which makes ages
repeatable instead of depending on when the tests run.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from flask import current_app, has_app_context


def utc_now() -> datetime:
    """The current time in UTC, from the app's configured clock when there is one."""
    clock: Callable[[], datetime] | None = current_app.config.get("HEATSHIELD_CLOCK") if has_app_context() else None
    return clock() if clock is not None else datetime.now(timezone.utc)


def as_utc(value: datetime | None) -> datetime | None:
    """Treat a stored time as UTC. SQLite hands back times without a time zone, but they were saved as UTC."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=timezone.utc)
