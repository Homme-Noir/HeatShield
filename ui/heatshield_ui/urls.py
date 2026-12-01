"""Routes for every app in ``FEATURE_APPS``, each under the ``url_prefix`` its own ``urls.py`` declares."""

from django.urls import include, path

from heatshield_ui.features import FEATURE_APPS, urls_module

urlpatterns = [path(urls_module(app).url_prefix, include(f"{app}.urls")) for app in FEATURE_APPS]
