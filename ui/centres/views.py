from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from centres import client
from core.api import ApiError
from core.responses import api_error_page


@login_required
def list_centres(request: HttpRequest) -> HttpResponse:
    try:
        centres = client.list_centres(request.user)
    except ApiError as exc:
        return api_error_page(request, exc)
    return render(request, "centres/list.html", {"centres": centres})
