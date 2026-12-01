from django.urls import path

from centres import views
from core.navigation import NavLink

app_name = "centres"
url_prefix = ""
nav = NavLink("Cooling centres", "centres:list")

urlpatterns = [path("", views.list_centres, name="list")]
