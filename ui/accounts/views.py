"""Public sign-up (Sprint 1 feedback) and sign-in. Password checking and sessions stay Django's own.

New accounts are always non-staff: the form only has username and two password fields, so a
posted ``is_staff`` is ignored. Django's password validators and hashing apply.
"""

from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.views import LoginView
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render


def signup(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("centres:list")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Account created. Sign in to continue.")
        return redirect("accounts:login")
    return render(request, "registration/signup.html", {"form": form})


class SignInView(LoginView):
    """Django's sign-in, except that rejected credentials answer HTTP 401 (US06a criterion 4).

    The page and its "didn't match" error are unchanged; only the status code says the sign-in
    was refused, so scripts and tests can tell a failed sign-in from a page that loaded.
    """

    redirect_authenticated_user = True

    def form_invalid(self, form: AuthenticationForm) -> HttpResponse:
        response = super().form_invalid(form)
        response.status_code = 401
        return response
