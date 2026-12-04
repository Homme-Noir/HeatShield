"""The real URLs plus a stand-in dashboard, so the "AI unavailable" link can be tested before
the dashboard (#15) is merged."""

from django.http import HttpResponse
from django.urls import include, path

from heatshield_ui.urls import urlpatterns as real_urlpatterns

dashboard = ([path("", lambda request: HttpResponse("dashboard"), name="show")], "dashboard")

urlpatterns = [*real_urlpatterns, path("dashboard-stand-in/", include(dashboard))]
