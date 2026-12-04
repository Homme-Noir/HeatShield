from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

PASSWORD = "a-good-test-password"


class LoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        get_user_model().objects.create_user("sam", password=PASSWORD, is_staff=True)

    def test_login_page_renders(self):
        self.assertContains(self.client.get("/accounts/login/"), "Sign in")

    def test_valid_login_redirects_to_centres(self):
        resp = self.client.post("/accounts/login/", {"username": "sam", "password": PASSWORD})
        self.assertRedirects(resp, "/", fetch_redirect_response=False)

    def test_wrong_password_stays_on_page(self):
        resp = self.client.post("/accounts/login/", {"username": "sam", "password": "nope"})
        self.assertContains(resp, "didn't match", status_code=401)  # US06a: rejected sign-in answers 401
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_ignores_offsite_next(self):
        resp = self.client.post(
            "/accounts/login/", {"username": "sam", "password": PASSWORD, "next": "https://evil.example/"}
        )
        self.assertEqual(resp["Location"], "/")

    def test_logout_needs_post(self):
        self.client.login(username="sam", password=PASSWORD)
        self.assertEqual(self.client.get("/accounts/logout/").status_code, 405)
        self.client.post("/accounts/logout/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_session_id_changes_on_login(self):
        self.client.get("/accounts/login/")
        session = self.client.session
        session["planted"] = "x"
        session.save()
        before = session.session_key
        self.client.post("/accounts/login/", {"username": "sam", "password": PASSWORD})
        self.assertNotEqual(self.client.session.session_key, before)


class SeedUsersTests(TestCase):
    @override_settings(DEBUG=True)
    def test_creates_staff_and_non_staff_and_is_repeatable(self):
        call_command("seed_users", stdout=StringIO())
        call_command("seed_users", stdout=StringIO())
        users = get_user_model().objects
        self.assertEqual(users.count(), 2)
        self.assertTrue(users.get(username="coordinator").is_staff)
        self.assertFalse(users.get(username="volunteer").is_staff)
        self.assertTrue(self.client.login(username="coordinator", password="coordinator-demo-pass"))

    @override_settings(DEBUG=False)
    def test_refuses_demo_passwords_outside_debug(self):
        with self.assertRaises(CommandError):
            call_command("seed_users", stdout=StringIO())
