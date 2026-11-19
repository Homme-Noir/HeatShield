from typing import Any

from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

from core import api


def list_centres(user: AbstractBaseUser | AnonymousUser) -> list[dict[str, Any]]:
    return api.call("GET", "/centres", user=user)
