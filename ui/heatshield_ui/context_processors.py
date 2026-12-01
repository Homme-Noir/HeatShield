"""Template context shared by every page."""

from typing import Any

from django.http import HttpRequest
from django.urls import reverse

from heatshield_ui.features import FEATURE_APPS, urls_module


def nav_links(request: HttpRequest) -> dict[str, Any]:
    """The nav links the signed-in user may see, in ``FEATURE_APPS`` order, as ``(label, url)`` pairs."""
    user = getattr(request, "user", None)  # absent when a page is rendered without the auth middleware
    if user is None or not user.is_authenticated:
        return {"nav_links": []}
    links = []
    for app in FEATURE_APPS:
        link = getattr(urls_module(app), "nav", None)
        if link is not None and (user.is_staff or not link.staff_only):
            links.append((link.label, reverse(link.url_name)))
    return {"nav_links": links}
