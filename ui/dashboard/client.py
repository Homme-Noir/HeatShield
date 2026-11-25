from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

from core import api


def availability(user: AbstractBaseUser | AnonymousUser) -> list[dict[str, Any]]:
    return api.call("GET", "/availability", user=user)


def request_counts(user: AbstractBaseUser | AnonymousUser) -> dict[str, int]:
    return api.call("GET", "/support-requests/counts", user=user)


def support_requests(user: AbstractBaseUser | AnonymousUser) -> list[dict[str, Any]]:
    return api.call("GET", "/support-requests", user=user)


def create_booking(
    user: AbstractBaseUser | AnonymousUser, *, centre_id: int, support_request_id: int
) -> dict[str, Any]:
    return api.call(
        "POST", "/bookings", user=user, json={"centre_id": centre_id, "support_request_id": support_request_id}
    )
