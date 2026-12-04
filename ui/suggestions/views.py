"""Staff page to ask for, approve, edit or reject AI triage suggestions (US08b page, using US08c's API).

AI output stays a pending suggestion until a staff member decides (US08b). The page only shows
suggestions and sends the decision: the API applies the rules (re-checking the centre on approval,
recording the audit trail), and any refusal it sends back is shown as a message.
"""

from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import NoReverseMatch, reverse
from django.utils.html import format_html
from django.views.decorators.http import require_POST

from core.api import ApiError
from core.responses import api_error_page
from suggestions import client

#: Kept in step with the API's CATEGORIES and PRIORITIES (support_requests/schemas.py). The API
#: still validates, so a mismatch shows as an error message rather than a wrong save.
CATEGORIES = (("welfare_check", "Welfare check"), ("cooling_support", "Cooling support"), ("other", "Other"))
PRIORITIES = (("low", "Low"), ("medium", "Medium"), ("high", "High"))
#: Requests that still need action, so triage can still help them.
OPEN_STATUSES = ("pending", "in_progress")
#: API refusals the user can act on, shown as a message on the page instead of an error page.
REFUSALS = (400, 404, 409)


def _require_staff(request: HttpRequest) -> None:
    if not request.user.is_staff:
        raise PermissionDenied


def _ai_unavailable_message() -> str:
    """Tell staff the AI failed and that the manual actions still work (US10a criterion 2).

    Links to the dashboard, where status and booking forms live, when that page exists.
    """
    text = (
        "AI suggestions are unavailable right now. You can still change the request's status and book a place manually"
    )
    try:
        dashboard = reverse("dashboard:show")
    except NoReverseMatch:
        return f"{text}."
    return format_html('{} on the <a href="{}" class="ai-unavailable-link">dashboard</a>.', text, dashboard)


def _back_with(request: HttpRequest, exc: ApiError, what: str) -> HttpResponse:
    if exc.status in REFUSALS:
        messages.error(request, f"{what} not saved: {exc}")
        return redirect("suggestions:review")
    return api_error_page(request, exc)


@login_required
def review(request: HttpRequest) -> HttpResponse:
    """Pending suggestions with their request, plus a form to ask for a new suggestion."""
    _require_staff(request)
    try:
        pending = client.pending_suggestions(request.user)
        requests_by_id = {r["id"]: r for r in client.support_requests(request.user)}
        centres = client.centres(request.user)
    except ApiError as exc:
        return api_error_page(request, exc)
    centre_names = {c["id"]: c["name"] for c in centres}
    with_pending = {s["support_request_id"] for s in pending}
    rows: list[dict[str, Any]] = [
        {
            "s": s,
            "request": requests_by_id.get(s["support_request_id"]),
            "centre_name": centre_names.get(s["centre_id"]),
        }
        for s in pending
    ]
    context = {
        "rows": rows,
        "centres": centres,
        "categories": CATEGORIES,
        "priorities": PRIORITIES,
        "triage_requests": [
            r for r in requests_by_id.values() if r["status"] in OPEN_STATUSES and r["id"] not in with_pending
        ],
    }
    return render(request, "suggestions/review.html", context)


@login_required
@require_POST
def triage(request: HttpRequest) -> HttpResponse:
    """Ask the AI adapter (mock by default) for a pending suggestion for one request."""
    _require_staff(request)
    try:
        support_request_id = int(request.POST["support_request_id"])
    except (KeyError, ValueError):
        messages.error(request, "Choose a request.")
        return redirect("suggestions:review")
    try:
        client.request_suggestion(request.user, support_request_id=support_request_id)
    except ApiError as exc:
        if exc.status in REFUSALS:
            return _back_with(request, exc, "Suggestion")
        messages.warning(request, _ai_unavailable_message())  # US10a criterion 2: carry on by hand
        return redirect("suggestions:review")
    messages.success(request, f"AI suggestion added for request #{support_request_id}. Review it below.")
    return redirect("suggestions:review")


@login_required
@require_POST
def approve(request: HttpRequest, suggestion_id: int) -> HttpResponse:
    """Confirm the suggestion as made. The API books its centre, re-checked now (US08d)."""
    _require_staff(request)
    try:
        result = client.approve(request.user, suggestion_id)
    except ApiError as exc:
        return _back_with(request, exc, "Approval")
    booked = " and a place was booked" if result.get("booking") else ""
    messages.success(request, f"Suggestion #{suggestion_id} approved{booked}.")
    return redirect("suggestions:review")


@login_required
@require_POST
def edit(request: HttpRequest, suggestion_id: int) -> HttpResponse:
    """Confirm the suggestion with staff changes. An empty centre means confirm without booking."""
    _require_staff(request)
    category = request.POST.get("category", "")
    priority = request.POST.get("priority", "")
    raw_centre = request.POST.get("centre_id", "")
    if category not in dict(CATEGORIES) or priority not in dict(PRIORITIES):
        messages.error(request, "Choose a category, a priority and a centre (or no booking).")
        return redirect("suggestions:review")
    # Only plain ASCII digits naming a positive id: str.isdigit() alone also accepts characters such
    # as "\u00b2" that int() cannot convert (found in review of #16).
    if raw_centre and not (raw_centre.isascii() and raw_centre.isdigit() and int(raw_centre) >= 1):
        messages.error(request, "Not a valid centre. Choose one from the list, or no booking.")
        return redirect("suggestions:review")
    centre_id = int(raw_centre) if raw_centre else None
    try:
        result = client.edit(request.user, suggestion_id, category=category, priority=priority, centre_id=centre_id)
    except ApiError as exc:
        return _back_with(request, exc, "Edit")
    booked = " and a place was booked" if result.get("booking") else ""
    messages.success(request, f"Suggestion #{suggestion_id} confirmed with your changes{booked}.")
    return redirect("suggestions:review")


@login_required
@require_POST
def reject(request: HttpRequest, suggestion_id: int) -> HttpResponse:
    """Reject the suggestion. The request is left unchanged and nothing is booked."""
    _require_staff(request)
    reason = request.POST.get("reason", "").strip()
    try:
        client.reject(request.user, suggestion_id, reason=reason)
    except ApiError as exc:
        return _back_with(request, exc, "Rejection")
    messages.success(request, f"Suggestion #{suggestion_id} rejected. The request was not changed.")
    return redirect("suggestions:review")
