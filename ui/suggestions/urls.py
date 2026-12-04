from django.urls import path

from suggestions import views

app_name = "suggestions"

urlpatterns = [
    path("", views.review, name="review"),
    path("triage/", views.triage, name="triage"),
    path("<int:suggestion_id>/approve/", views.approve, name="approve"),
    path("<int:suggestion_id>/edit/", views.edit, name="edit"),
    path("<int:suggestion_id>/reject/", views.reject, name="reject"),
]
