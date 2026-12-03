"""Public sign-up (Sprint 1 feedback). Sign-in and sign-out stay on Django's own views.

New accounts are always non-staff: the form only has username and two password fields, so a
posted ``is_staff`` is ignored. Django's password validators and hashing apply.
"""

from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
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
