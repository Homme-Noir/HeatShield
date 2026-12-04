from django.urls import path

from dashboard import views

app_name = "dashboard"

urlpatterns = [
    path("", views.show, name="show"),
    path("bookings/", views.create_booking, name="create_booking"),
    path("status/", views.update_status, name="update_status"),
]
