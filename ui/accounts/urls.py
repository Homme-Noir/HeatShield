"""Sign-up, sign-in and sign-out.

Sign-in and sign-out use Django's own views, so password checking and session handling are not ours to get wrong;
sign-in only changes the status code for rejected credentials to 401 (US06a).
"""

from django.contrib.auth import views as auth_views
from django.urls import path

from accounts import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.SignInView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", views.signup, name="signup"),
]
