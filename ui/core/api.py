"""The only place Django talks to Flask. Each slice has a small client.py on top of `call`."""

from typing import Any

import requests
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, AnonymousUser


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def role_of(user: AbstractBaseUser | AnonymousUser) -> str:
    return "staff" if getattr(user, "is_staff", False) else "user"


def call(method: str, path: str, *, user: AbstractBaseUser | AnonymousUser, **kwargs: Any) -> Any:
    """Call the API as `user`. Raises ApiError for network failures, unreadable replies and 4xx/5xx."""
    if not user.is_authenticated:
        raise ApiError("Sign in first.", 401)
    headers = {
        "X-Service-Token": settings.HEATSHIELD_SERVICE_TOKEN,
        "X-Actor": user.get_username(),
        "X-Actor-Role": role_of(user),
    }
    try:
        resp = requests.request(
            method,
            settings.HEATSHIELD_API_URL.rstrip("/") + path,
            headers=headers,
            timeout=settings.HEATSHIELD_API_TIMEOUT,
            **kwargs,
        )
    except requests.RequestException as exc:
        raise ApiError("The HeatShield API is not reachable.") from exc
    try:
        body = resp.json()
    except ValueError:
        raise ApiError("The HeatShield API sent an unreadable reply.", resp.status_code) from None
    if resp.status_code >= 400:
        message = body.get("error", "Request failed") if isinstance(body, dict) else "Request failed"
        raise ApiError(message, resp.status_code)
    return body
