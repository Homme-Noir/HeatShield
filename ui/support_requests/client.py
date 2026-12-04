from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

from core import api


def list_support_requests(
    user: AbstractBaseUser | AnonymousUser,
    *,
    filters: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    return api.call(
        "GET",
        "/support-requests",
        user=user,
        params=filters or {},
    )


def get_support_request(
    user: AbstractBaseUser | AnonymousUser,
    request_id: int,
) -> dict[str, Any]:
    return api.call(
        "GET",
        f"/support-requests/{request_id}",
        user=user,
    )
