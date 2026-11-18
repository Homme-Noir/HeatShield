from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.api import ApiError

CENTRES = [
    {"id": 1, "name": "Elm Street Library", "area": "Central", "capacity": 15, "is_open": True},
    {"id": 2, "name": "Station Road Chapel", "area": "West", "capacity": 25, "is_open": False},
]


class CentreListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("vic", password="x" * 12)

    def setUp(self):
        self.client.force_login(self.user)

    def test_anonymous_is_sent_to_login(self):
        self.client.logout()
        resp = self.client.get("/")
        self.assertRedirects(resp, "/accounts/login/?next=/", fetch_redirect_response=False)

    @patch("centres.views.client.list_centres", return_value=CENTRES)
    def test_lists_centres_and_marks_closed(self, lst):
        resp = self.client.get("/")
        self.assertContains(resp, "Elm Street Library")
        self.assertContains(resp, "Closed")
        self.assertEqual(lst.call_args.args[0], self.user)

    @patch("centres.views.client.list_centres", return_value=[])
    def test_empty_state(self, _m):
        self.assertContains(self.client.get("/"), "No centres yet")

    @patch("centres.views.client.list_centres", side_effect=ApiError("The HeatShield API is not reachable."))
    def test_api_down_is_503(self, _m):
        self.assertContains(self.client.get("/"), "not reachable", status_code=503)

    @patch("centres.views.client.list_centres")
    def test_names_are_escaped(self, lst):
        lst.return_value = [{**CENTRES[0], "name": "<script>alert(1)</script>"}]
        body = self.client.get("/").content.decode()
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)

    @patch("centres.views.client.list_centres", return_value=CENTRES)
    def test_page_is_built_for_narrow_screens(self, _m):
        body = self.client.get("/").content.decode()
        self.assertIn('name="viewport"', body)
        self.assertIn('data-label="Status"', body)
