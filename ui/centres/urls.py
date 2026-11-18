from django.urls import path

from centres import views

urlpatterns = [path("", views.centre_list, name="centre_list")]
