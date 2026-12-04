"""Django is the UI. It owns user accounts (django.contrib.auth, its own SQLite file and migrations).
HeatShield records live behind the Flask API, which Django calls on the signed-in user's behalf."""

import os
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("HEATSHIELD_ENV", "production") == "development"
RUNNING_TESTS = len(sys.argv) > 1 and sys.argv[1] == "test"

SECRET_KEY = os.environ.get("HEATSHIELD_UI_SECRET", "")
HEATSHIELD_SERVICE_TOKEN = os.environ.get("HEATSHIELD_SERVICE_TOKEN", "")

DEV_SERVICE_TOKEN = "dev-service-token"  # noqa: S105 - local development default, refused below in production

if DEBUG or RUNNING_TESTS:
    SECRET_KEY = SECRET_KEY or "dev-only-not-a-secret"
    HEATSHIELD_SERVICE_TOKEN = HEATSHIELD_SERVICE_TOKEN or DEV_SERVICE_TOKEN
else:
    if len(SECRET_KEY) < 32:
        raise ImproperlyConfigured("Set HEATSHIELD_UI_SECRET to at least 32 characters.")
    if len(HEATSHIELD_SERVICE_TOKEN) < 16 or HEATSHIELD_SERVICE_TOKEN == DEV_SERVICE_TOKEN:
        raise ImproperlyConfigured("Set HEATSHIELD_SERVICE_TOKEN to the API's token (16+ characters).")

ALLOWED_HOSTS = [h for h in os.environ.get("HEATSHIELD_UI_HOSTS", "localhost,127.0.0.1").split(",") if h]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "core",
    "accounts",
    "centres",
    "dashboard",
    "suggestions",
    "support_requests",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("HEATSHIELD_UI_DB", str(BASE_DIR / "ui.sqlite3")),
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
LOGIN_URL = "accounts:login"
# Bootstrap alert colours for Django messages (error -> danger).
MESSAGE_TAGS = {40: "danger"}
LOGIN_REDIRECT_URL = "centres:list"
LOGOUT_REDIRECT_URL = "accounts:login"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

# HTTPS outside development. Behind a proxy that ends TLS, also set HEATSHIELD_UI_BEHIND_PROXY=1 so Django
# trusts the proxy's X-Forwarded-Proto header (only do this if the proxy always sets or strips that header).
ENFORCE_HTTPS = not DEBUG and not RUNNING_TESTS
SECURE_SSL_REDIRECT = ENFORCE_HTTPS
# short while HTTPS is new; raise it once it is proven
SECURE_HSTS_SECONDS = 3600 if ENFORCE_HTTPS else 0
if ENFORCE_HTTPS and os.environ.get("HEATSHIELD_UI_BEHIND_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

ROOT_URLCONF = "heatshield_ui.urls"
WSGI_APPLICATION = "heatshield_ui.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.navigation",
            ]
        },
    }
]

USE_TZ = True
TIME_ZONE = "Europe/London"
STATIC_URL = "static/"

HEATSHIELD_UI_API_URL = os.environ.get("HEATSHIELD_UI_API_URL", "http://127.0.0.1:5000")
HEATSHIELD_API_TIMEOUT = (3, 5)
