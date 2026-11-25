from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

from core import api


def availability(user: AbstractBaseUser | AnonymousUser) -> list[dict[str, Any]]:
    return api.call("GET", "/availability", user=user)


def request_counts(user: AbstractBaseUser | AnonymousUser) -> dict[str, int]:
    return api.call("GET", "/support-requests/counts", user=user)
