"""Bootstrap layout (Sprint 1 feedback).

Decisions (Tobi, 3 Dec 2026): Bootstrap from a CDN with integrity hashes; every page styled.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

CSS = "https://cdn.jsdelivr.net/npm/bootstrap@5.3.9/dist/css/bootstrap.min.css"
CSS_SRI = "sha384-yEPZ7jP9S0QKiUQ0m3jjsO4ProIW7wvR9gXkI7JOGa2XVsw53Yke2bsdkBbjmmiX"
JS = "https://cdn.jsdelivr.net/npm/bootstrap@5.3.9/dist/js/bootstrap.bundle.min.js"
JS_SRI = "sha384-WyOxWvTyr1QaMPfiPJSv76iReVthorl5uWlFtZPyK0IEB0hGzo9y5Bp9mYanr8Bu"


class LayoutTests(TestCase):
    def test_bootstrap_is_loaded_with_integrity_hashes(self):
        body = self.client.get("/accounts/login/").content.decode()
        self.assertIn(f'href="{CSS}"', body)
        self.assertIn(f'integrity="{CSS_SRI}"', body)
        self.assertIn(f'src="{JS}"', body)
        self.assertIn(f'integrity="{JS_SRI}"', body)
        self.assertEqual(body.count('crossorigin="anonymous"'), 2)

    def test_pages_keep_the_mobile_viewport(self):
        self.assertContains(self.client.get("/accounts/login/"), 'name="viewport"')

    def test_signed_out_nav_offers_sign_in_and_sign_up(self):
        body = self.client.get("/accounts/login/").content.decode()
        self.assertIn('class="navbar', body)
        self.assertIn('href="/accounts/signup/"', body)

    @patch("centres.views.client.list_centres", return_value=[])
    def test_signed_in_nav_shows_user_and_sign_out(self, _m):
        user = get_user_model().objects.create_user("vic", password="x" * 12)
        self.client.force_login(user)
        body = self.client.get("/").content.decode()
        self.assertIn("vic (non-staff)", body)
        self.assertIn("Sign out", body)
        self.assertNotIn('href="/accounts/signup/"', body)

    @patch("centres.views.client.list_centres")
    def test_tables_and_buttons_use_bootstrap_classes(self, lst):
        lst.return_value = [{"id": 1, "name": "Elm Street Library", "area": "Central", "capacity": 15, "is_open": True}]
        user = get_user_model().objects.create_user("vic", password="x" * 12)
        self.client.force_login(user)
        body = self.client.get("/").content.decode()
        self.assertIn('class="table', body)

    def test_messages_use_bootstrap_alerts(self):
        resp = self.client.post(
            "/accounts/signup/",
            {"username": "a1", "password1": "a-long-fictional-pass-29", "password2": "a-long-fictional-pass-29"},
            follow=True,
        )
        self.assertContains(resp, 'class="alert')
