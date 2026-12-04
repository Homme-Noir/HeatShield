from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from core.api import ApiError
from core.responses import api_error_page
from dashboard import client

#: Requests that can still be booked. Completed requests are not offered (US07c: "an open request").
OPEN_STATUSES = ("pending", "in_progress")
#: API refusals that are the user's to fix, so they are shown as a message on the dashboard.
REFUSALS = (400, 404, 409)
#: Statuses staff can set from the dashboard (US07c criterion 2), with their labels. All three,
#: so a completed request can be reopened; the API still validates every change.
STATUS_CHOICES = (("pending", "Pending"), ("in_progress", "In progress"), ("completed", "Completed"))


def _require_staff(request: HttpRequest) -> None:
    """The dashboard is for staff (the nav only links it for them); refuse others before calling the API."""
    if not request.user.is_staff:
        raise PermissionDenied


def format_age(minutes: int) -> str:
    """Write an age in minutes as hours and minutes, e.g. 200 -> "3h 20m" (decision: Tobi, 3 Dec)."""
    hours, mins = divmod(minutes, 60)
    return f"{hours}h {mins}m" if hours else f"{mins}m"


def _waiting(ages: dict[str, Any], all_requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Unresolved requests for the 'Waiting longest' panel (US12c), in the API's order: oldest first,
    those with no age last. Names come from the request list, which the age endpoint doesn't return."""
    names = {r["id"]: r.get("requester_name", "") for r in all_requests}
    return [
        {
            "id": e["id"],
            "name": names.get(e["id"], ""),
            "area": e["area"],
            "emergency": e.get("emergency_flag", False),
            "age": None if e.get("age_minutes") is None else format_age(e["age_minutes"]),
            "note": e.get("age_note"),
        }
        for e in ages.get("requests", [])
    ]


@login_required
def show(request: HttpRequest) -> HttpResponse:
    """Availability, request counts (US07b) and the booking and status forms (US07c)."""
    _require_staff(request)
    try:
        centres = client.availability(request.user)
        counts = client.request_counts(request.user)
        all_requests = client.support_requests(request.user)
    except ApiError as exc:
        return api_error_page(request, exc)
    try:
        waiting: list[dict[str, Any]] | None = _waiting(client.request_ages(request.user), all_requests)
    except ApiError:
        waiting = None  # the rest of the dashboard still works without waiting times
    context = {
        "waiting": waiting,
        "centres": centres,
        "counts": counts,
        "open_requests": [r for r in all_requests if r["status"] in OPEN_STATUSES],
        "bookable_centres": [c for c in centres if c["can_book"]],
        "all_requests": all_requests,
        "status_choices": STATUS_CHOICES,
    }
    return render(request, "dashboard/show.html", context)


@login_required
@require_POST
def create_booking(request: HttpRequest) -> HttpResponse:
    """Book a place for a request at a centre, then return to the dashboard (US07c criterion 1)."""
    _require_staff(request)
    try:
        support_request_id = int(request.POST["support_request_id"])
        centre_id = int(request.POST["centre_id"])
    except (KeyError, ValueError):
        messages.error(request, "Choose a request and a centre.")
        return redirect("dashboard:show")
    try:
        client.create_booking(request.user, centre_id=centre_id, support_request_id=support_request_id)
    except ApiError as exc:
        if exc.status in REFUSALS:
            messages.error(request, f"Booking not saved: {exc}")
            return redirect("dashboard:show")
        return api_error_page(request, exc)
    messages.success(request, "Booking saved.")
    return redirect("dashboard:show")


@login_required
@require_POST
def update_status(request: HttpRequest) -> HttpResponse:
    """Change a request's status, then return to the dashboard (US07c criterion 2)."""
    _require_staff(request)
    status = request.POST.get("status", "")
    try:
        request_id = int(request.POST["support_request_id"])
    except (KeyError, ValueError):
        request_id = None
    if request_id is None or status not in dict(STATUS_CHOICES):
        messages.error(request, "Choose a request and a status.")
        return redirect("dashboard:show")
    try:
        client.update_status(request.user, request_id=request_id, status=status)
    except ApiError as exc:
        if exc.status in REFUSALS:
            messages.error(request, f"Status not saved: {exc}")
            return redirect("dashboard:show")
        return api_error_page(request, exc)
    messages.success(request, "Status updated.")
    return redirect("dashboard:show")
