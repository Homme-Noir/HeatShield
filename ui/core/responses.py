from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from core.api import ApiError


def api_error_page(request: HttpRequest, exc: ApiError) -> HttpResponse:
    """Show an API failure. 401 from the API means the UI is misconfigured (wrong token), so it is a 503 here."""
    if exc.status in (403, 404):
        status = exc.status
    elif exc.status is None or exc.status == 401 or exc.status >= 500:
        status = 503
    else:
        status = 400
    return render(request, "core/error.html", {"message": str(exc)}, status=status)
