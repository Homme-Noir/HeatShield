"""Public sign-up (Sprint 1 feedback: the app had no user creation).

Decisions (Tobi, 3 Dec 2026):
- Anyone can sign up. New accounts are always non-staff; nobody can choose staff at sign-up.
- After signing up, the person is sent to the sign-in page (not signed in automatically).
- Django's own password rules and hashing are used.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase

GOOD = {"username": "newperson", "password1": "a-long-fictional-pass-29", "password2": "a-long-fictional-pass-29"}


class SignupTests(TestCase):
    def test_sign_up_page_renders_with_a_form(self):
        resp = self.client.get("/accounts/signup/")
        self.assertContains(resp, "Create an account")
        self.assertContains(resp, 'name="password1"')

    def test_signing_up_creates_a_non_staff_user_and_goes_to_sign_in(self):
        resp = self.client.post("/accounts/signup/", GOOD)
        self.assertRedirects(resp, "/accounts/login/", fetch_redirect_response=False)
        user = get_user_model().objects.get(username="newperson")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_sign_up_does_not_sign_the_person_in(self):
        self.client.post("/accounts/signup/", GOOD)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_new_account_can_then_sign_in(self):
        self.client.post("/accounts/signup/", GOOD)
        resp = self.client.post("/accounts/login/", {"username": "newperson", "password": GOOD["password1"]})
        self.assertRedirects(resp, "/", fetch_redirect_response=False)

    def test_sending_is_staff_cannot_make_a_staff_account(self):
        self.client.post("/accounts/signup/", {**GOOD, "is_staff": "on", "is_superuser": "on"})
        user = get_user_model().objects.get(username="newperson")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_password_is_hashed_not_stored_as_typed(self):
        self.client.post("/accounts/signup/", GOOD)
        user = get_user_model().objects.get(username="newperson")
        self.assertNotEqual(user.password, GOOD["password1"])
        self.assertTrue(user.check_password(GOOD["password1"]))

    def test_duplicate_username_shows_an_error_and_creates_nothing(self):
        get_user_model().objects.create_user("newperson", password="x" * 12)
        resp = self.client.post("/accounts/signup/", GOOD)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "already exists")
        self.assertEqual(get_user_model().objects.filter(username="newperson").count(), 1)

    def test_weak_or_mismatched_passwords_are_refused(self):
        for p1, p2 in (("short", "short"), ("password123", "password123"), (GOOD["password1"], "different-pass-41")):
            resp = self.client.post(
                "/accounts/signup/", {"username": f"u{len(p1)}{p2[:3]}", "password1": p1, "password2": p2}
            )
            self.assertEqual(resp.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username__startswith="u").exists())

    def test_signed_in_users_are_sent_away_from_sign_up(self):
        get_user_model().objects.create_user("sam", password="x" * 12)
        self.client.login(username="sam", password="x" * 12)
        self.assertRedirects(self.client.get("/accounts/signup/"), "/", fetch_redirect_response=False)

    def test_sign_in_page_links_to_sign_up(self):
        self.assertContains(self.client.get("/accounts/login/"), 'href="/accounts/signup/"')

    def test_sign_up_form_has_csrf_protection(self):
        self.assertContains(self.client.get("/accounts/signup/"), "csrfmiddlewaretoken")
