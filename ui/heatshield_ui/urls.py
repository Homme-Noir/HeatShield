from django.urls import include, path

urlpatterns = [
    path("", include("centres.urls")),
    path("accounts/", include("accounts.urls")),
    path("suggestions/", include("suggestions.urls")),
]
