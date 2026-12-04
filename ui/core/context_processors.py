"""The header menu, built from the sections that exist in this build.

A section's link appears only if its URL name can be reversed, so a new page needs no edit to
base.html: its app's URLs are enough. Staff-only sections are hidden from other users (the API
still enforces permissions; hiding a link is only convenience).
"""

from typing import Any

from django.http import HttpRequest
from django.urls import NoReverseMatch, reverse

#: (URL name, label, staff only, URL namespace), in the order shown in the header.
SECTIONS: tuple[tuple[str, str, bool, str], ...] = (
    ("dashboard:show", "Dashboard", True, "dashboard"),
    ("support_requests:list", "Support queue", True, "support_requests"),
    ("suggestions:review", "AI suggestions", True, "suggestions"),
    ("centres:list", "Cooling centres", False, "centres"),
)


def navigation(request: HttpRequest) -> dict[str, Any]:
    """Return ``nav_sections``: the links this user may see, each marked if it is the current section."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"nav_sections": []}
    match = getattr(request, "resolver_match", None)
    current = match.namespace if match else None
    sections = []
    for url_name, label, staff_only, namespace in SECTIONS:
        if staff_only and not user.is_staff:
            continue
        try:
            url = reverse(url_name)
        except NoReverseMatch:
            continue
        sections.append({"label": label, "url": url, "current": namespace == current})
    return {"nav_sections": sections}
