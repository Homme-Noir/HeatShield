from django.urls import path

from support_requests import views

app_name = "support_requests"

urlpatterns = [
    path("", views.list_requests, name="list"),
    path("<int:request_id>/", views.detail, name="detail"),
]
