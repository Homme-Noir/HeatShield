"""US06a criterion 4: seeded staff and non-staff accounts sign in with their role recognised, and
invalid credentials are rejected with HTTP 401 (the sign-in form is shown again with its error)."""

from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings

LOGIN = "/accounts/login/"


@override_settings(DEBUG=True)  # seed_users only creates demo passwords in development
@patch("centres.views.client.list_centres", return_value=[])  # the page after sign-in; no API in tests
class SeededSignInTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_users", stdout=StringIO())

    def sign_in(self, username, password):
        return self.client.post(LOGIN, {"username": username, "password": password}, follow=True)

    def test_seeded_staff_account_signs_in_as_staff(self, _centres):
        resp = self.sign_in("coordinator", "coordinator-demo-pass")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["user"].is_staff)
        self.assertContains(resp, "coordinator (staff)")

    def test_seeded_non_staff_account_signs_in_as_non_staff(self, _centres):
        resp = self.sign_in("volunteer", "volunteer-demo-pass")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.context["user"].is_staff)
        self.assertContains(resp, "volunteer (non-staff)")

    def test_wrong_password_is_rejected_with_401_and_the_form_again(self, _centres):
        resp = self.client.post(LOGIN, {"username": "coordinator", "password": "wrong-password"})
        self.assertEqual(resp.status_code, 401)
        self.assertContains(resp, "didn't match", status_code=401)
        self.assertContains(resp, 'name="password"', status_code=401)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_unknown_user_is_rejected_with_401(self, _centres):
        resp = self.client.post(LOGIN, {"username": "nobody", "password": "anything-at-all"})
        self.assertEqual(resp.status_code, 401)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_empty_form_is_rejected_with_401(self, _centres):
        self.assertEqual(self.client.post(LOGIN, {}).status_code, 401)

    def test_opening_the_sign_in_page_is_still_200(self, _centres):
        self.assertEqual(self.client.get(LOGIN).status_code, 200)
