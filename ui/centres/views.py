"""Cooling-centre pages, including the centre-closure change request (Sprint 2).

Staff close or reopen a centre (closing asks for confirmation first), see the bookings the API
flagged for reassignment, and move or cancel them one at a time. The pages only show data and send
staff decisions; the API applies the rules (staff only, capacity and open checks, audit trail) and
any refusal it sends back is shown as a message.
"""

from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from centres import client
from core.api import ApiError
from core.responses import api_error_page

#: API refusals the user can act on, shown as a message instead of an error page.
REFUSALS = (400, 404, 409)


def _require_staff(request: HttpRequest) -> None:
    if not request.user.is_staff:
        raise PermissionDenied


def _find(centres: list[dict[str, Any]], centre_id: int) -> dict[str, Any]:
    for centre in centres:
        if centre["id"] == centre_id:
            return centre
    raise Http404("Centre not found")


def _back_to_centre(request: HttpRequest, centre_id: int, exc: ApiError, what: str) -> HttpResponse:
    if exc.status in REFUSALS:
        messages.error(request, f"{what}: {exc}")
        if exc.status == 404:  # the centre or booking is gone, so its page would fail too
            return redirect("centres:list")
        return redirect("centres:detail", centre_id=centre_id)
    return api_error_page(request, exc)


@login_required
def list_centres(request: HttpRequest) -> HttpResponse:
    try:
        centres = client.list_centres(request.user)
    except ApiError as exc:
        return api_error_page(request, exc)
    return render(request, "centres/list.html", {"centres": centres})


@login_required
def centre_detail(request: HttpRequest, centre_id: int) -> HttpResponse:
    """One centre. Staff also see bookings needing reassignment and where each can move to."""
    try:
        if not request.user.is_staff:
            centre = _find(client.list_centres(request.user), centre_id)
            return render(request, "centres/detail.html", {"centre": centre})
        centres = client.availability(request.user)
        centre = _find(centres, centre_id)
        flagged = client.affected_bookings(request.user, centre_id)
    except ApiError as exc:
        return api_error_page(request, exc)
    # Only open centres with a free place, never the centre itself (decision: show places left).
    targets = [c for c in centres if c["can_book"] and c["id"] != centre_id]
    return render(request, "centres/detail.html", {"centre": centre, "flagged": flagged, "targets": targets})


@login_required
def close_centre(request: HttpRequest, centre_id: int) -> HttpResponse:
    """GET asks for confirmation (with the number of bookings to be flagged); POST closes."""
    _require_staff(request)
    if request.method == "POST":
        try:
            client.set_open(request.user, centre_id, False)
        except ApiError as exc:
            return _back_to_centre(request, centre_id, exc, "Centre not closed")
        messages.success(request, "Centre closed. Its active bookings now need reassignment.")
        return redirect("centres:detail", centre_id=centre_id)
    try:
        centre = _find(client.availability(request.user), centre_id)
    except ApiError as exc:
        return api_error_page(request, exc)
    return render(request, "centres/close_confirm.html", {"centre": centre})


@login_required
@require_POST
def reopen_centre(request: HttpRequest, centre_id: int) -> HttpResponse:
    """Reopen a centre. Bookings still flagged stay flagged; staff decide each one."""
    _require_staff(request)
    try:
        client.set_open(request.user, centre_id, True)
    except ApiError as exc:
        return _back_to_centre(request, centre_id, exc, "Centre not reopened")
    messages.success(request, "Centre reopened. Any bookings still flagged need a decision.")
    return redirect("centres:detail", centre_id=centre_id)


@login_required
@require_POST
def reassign_booking(request: HttpRequest, centre_id: int, booking_id: int) -> HttpResponse:
    _require_staff(request)
    raw = request.POST.get("centre_id", "")
    if not raw:
        messages.error(request, f"Booking #{booking_id} not moved: choose a centre.")
        return redirect("centres:detail", centre_id=centre_id)
    # Only plain ASCII digits naming a positive id: str.isdigit() alone also accepts characters such
    # as "\u00b2" that int() cannot convert (the defect Kayode found in #16).
    if not (raw.isascii() and raw.isdigit() and int(raw) >= 1):
        messages.error(request, f"Booking #{booking_id} not moved: not a valid centre.")
        return redirect("centres:detail", centre_id=centre_id)
    try:
        client.reassign(request.user, booking_id, int(raw))
    except ApiError as exc:
        return _back_to_centre(request, centre_id, exc, f"Booking #{booking_id} not moved")
    messages.success(request, f"Booking #{booking_id} moved.")
    return redirect("centres:detail", centre_id=centre_id)


@login_required
@require_POST
def cancel_booking(request: HttpRequest, centre_id: int, booking_id: int) -> HttpResponse:
    _require_staff(request)
    try:
        client.cancel_booking(request.user, booking_id)
    except ApiError as exc:
        return _back_to_centre(request, centre_id, exc, f"Booking #{booking_id} not cancelled")
    messages.success(request, f"Booking #{booking_id} cancelled.")
    return redirect("centres:detail", centre_id=centre_id)
