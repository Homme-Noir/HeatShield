from django.urls import include, path

urlpatterns = [
    path("", include("centres.urls")),
    path("accounts/", include("accounts.urls")),
    path("support-requests/", include("support_requests.urls")),
]
