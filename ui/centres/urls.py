from django.urls import path

from centres import views

app_name = "centres"

urlpatterns = [path("", views.list_centres, name="list")]
