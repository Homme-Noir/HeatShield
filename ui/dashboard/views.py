from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from core.api import ApiError
from core.responses import api_error_page
from dashboard import client


@login_required
def show(request: HttpRequest) -> HttpResponse:
    """Availability per cooling centre and outstanding/completed request counts (US07b)."""
    try:
        centres = client.availability(request.user)
        counts = client.request_counts(request.user)
    except ApiError as exc:
        return api_error_page(request, exc)
    return render(request, "dashboard/show.html", {"centres": centres, "counts": counts})
