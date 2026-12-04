from django.urls import include, path

urlpatterns = [
    path("", include("centres.urls")),
    path("accounts/", include("accounts.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("suggestions/", include("suggestions.urls")),
    path("support-requests/", include("support_requests.urls")),
]
