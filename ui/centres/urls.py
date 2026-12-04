from django.urls import path

from centres import views

app_name = "centres"

urlpatterns = [
    path("", views.list_centres, name="list"),
    path("centres/<int:centre_id>/", views.centre_detail, name="detail"),
    path("centres/<int:centre_id>/close/", views.close_centre, name="close"),
    path("centres/<int:centre_id>/reopen/", views.reopen_centre, name="reopen"),
    path("centres/<int:centre_id>/bookings/<int:booking_id>/reassign/", views.reassign_booking, name="reassign"),
    path("centres/<int:centre_id>/bookings/<int:booking_id>/cancel/", views.cancel_booking, name="cancel"),
]
