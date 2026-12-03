from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from core.api import ApiError
from core.responses import api_error_page
from support_requests import client
from support_requests.search import search_requests

FILTER_FIELDS = ("category", "status", "priority", "area")


@login_required
def list_requests(request: HttpRequest) -> HttpResponse:
    if not request.user.is_staff:
        raise PermissionDenied

    keyword = request.GET.get("q", "").strip()

    filters = {
        field: request.GET.get(field, "").strip() for field in FILTER_FIELDS if request.GET.get(field, "").strip()
    }

    try:
        requests = client.list_support_requests(request.user, filters=filters)
    except ApiError as exc:
        return api_error_page(request, exc)

    results = search_requests(requests, keyword)

    return render(
        request,
        "support_requests/list.html",
        {
            "support_requests": results,
            "keyword": keyword,
            "filters": filters,
        },
    )


@login_required
def detail(request: HttpRequest, request_id: int) -> HttpResponse:
    if not request.user.is_staff:
        raise PermissionDenied

    try:
        support_request = client.get_support_request(request.user, request_id)
    except ApiError as exc:
        return api_error_page(request, exc)

    return render(
        request,
        "support_requests/detail.html",
        {"support_request": support_request},
    )
