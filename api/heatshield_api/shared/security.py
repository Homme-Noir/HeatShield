"""Who is calling. Django logs people in and calls the API on their behalf.

Every call carries the shared service token (proves the caller is from the Django UI) plus the
acting user's name and role. Without a valid token the actor headers are ignored.
  - no or wrong token, or no actor          -> 401
  - `@require_actor(staff=True)` and role is not staff -> 403
Limit: anyone holding the service token can claim any user. Keep it secret (ADR-003).
"""

from __future__ import annotations

import hmac
from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import Final, ParamSpec, TypeVar

from flask import current_app, g, request

from heatshield_api.shared.errors import AuthenticationError, ForbiddenError

TOKEN_HEADER: Final = "HeatShield-Service-Token"  # noqa: S105 - a header name, not a secret
ACTOR_HEADER: Final = "HeatShield-Actor"
ROLE_HEADER: Final = "HeatShield-Actor-Role"
ROLES: Final = frozenset({"staff", "non_staff"})

P = ParamSpec("P")
R = TypeVar("R")


@dataclass(frozen=True, slots=True)
class Actor:
    username: str
    role: str

    @property
    def is_staff(self) -> bool:
        return self.role == "staff"


def _token_ok(supplied: str) -> bool:
    expected: str = current_app.config["HEATSHIELD_SERVICE_TOKEN"]
    return bool(expected) and hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))


def authenticate() -> Actor:
    if not _token_ok(request.headers.get(TOKEN_HEADER, "")):
        raise AuthenticationError("authentication required")
    username = request.headers.get(ACTOR_HEADER, "").strip()
    role = request.headers.get(ROLE_HEADER, "")
    if not username or len(username) > 150 or role not in ROLES:
        raise AuthenticationError("authentication required")
    return Actor(username, role)


def require_actor(*, staff: bool = False) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Route decorator. Puts the caller in `g.actor`. Use staff=True for anything that changes records."""

    def decorator(view: Callable[P, R]) -> Callable[P, R]:
        @wraps(view)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            actor = authenticate()
            if staff and not actor.is_staff:
                raise ForbiddenError("staff role required")
            g.actor = actor
            return view(*args, **kwargs)

        return wrapper

    return decorator


def current_actor() -> Actor:
    actor: Actor = g.actor
    return actor
