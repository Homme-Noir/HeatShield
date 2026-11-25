"""Tests for the staff dashboard page (US07b): availability and request counts.

The API is never called: each test patches the functions in ``dashboard/client.py`` (as the
centres tests do) and checks what the page shows. The API tests in ``api/tests`` prove the
numbers themselves are right; these prove the page displays them and marks full or closed centres.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.api import ApiError

URL = "/dashboard/"

AVAILABILITY = [
    {
        "id": 1,
        "name": "Riverside Community Hall",
        "area": "North",
        "capacity": 40,
        "is_open": True,
        "booked": 3,
        "remaining": 37,
        "can_book": True,
    },
    {
        "id": 2,
        "name": "Old Mill Youth Club",
        "area": "East",
        "capacity": 2,
        "is_open": True,
        "booked": 2,
        "remaining": 0,
        "can_book": False,
    },
    {
        "id": 3,
        "name": "Station Road Chapel",
        "area": "West",
        "capacity": 25,
        "is_open": False,
        "booked": 0,
        "remaining": 25,
        "can_book": False,
    },
]
COUNTS = {"outstanding": 2, "completed": 1, "total": 3}


@patch("dashboard.views.client.request_counts", return_value=COUNTS)
@patch("dashboard.views.client.availability", return_value=AVAILABILITY)
class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)

    def setUp(self):
        self.client.force_login(self.user)

    def test_anonymous_is_sent_to_login(self, _availability, _counts):
        self.client.logout()
        resp = self.client.get(URL)
        self.assertRedirects(resp, f"/accounts/login/?next={URL}", fetch_redirect_response=False)

    def test_calls_the_api_as_the_signed_in_user(self, availability, counts):
        self.client.get(URL)
        self.assertEqual(availability.call_args.args[0], self.user)
        self.assertEqual(counts.call_args.args[0], self.user)

    def test_shows_capacity_booked_and_remaining_for_each_centre(self, _availability, _counts):
        resp = self.client.get(URL)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Riverside Community Hall")
        self.assertContains(resp, '<td data-label="Capacity">40</td>', html=True)
        self.assertContains(resp, '<td data-label="Booked">3</td>', html=True)
        self.assertContains(resp, '<td data-label="Remaining">37</td>', html=True)

    def test_full_centre_is_marked_full(self, _availability, _counts):
        self.assertContains(self.client.get(URL), "Full")

    def test_closed_centre_is_marked_closed(self, _availability, _counts):
        self.assertContains(self.client.get(URL), "Closed")

    def test_open_centre_with_space_is_not_marked_full_or_closed(self, availability, _counts):
        availability.return_value = [AVAILABILITY[0]]
        body = self.client.get(URL).content.decode()
        self.assertNotIn("Full", body)
        self.assertNotIn("Closed", body)

    def test_shows_outstanding_and_completed_counts(self, _availability, _counts):
        resp = self.client.get(URL)
        self.assertContains(resp, "Outstanding")
        self.assertContains(resp, "Completed")
        self.assertEqual(resp.context["counts"], COUNTS)

    def test_api_down_shows_error_page(self, availability, _counts):
        availability.side_effect = ApiError("The HeatShield API is not reachable.")
        self.assertContains(self.client.get(URL), "not reachable", status_code=503)

    def test_names_are_escaped(self, availability, _counts):
        availability.return_value = [{**AVAILABILITY[0], "name": "<script>alert(1)</script>"}]
        body = self.client.get(URL).content.decode()
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)

    def test_page_is_built_for_narrow_screens(self, _availability, _counts):
        body = self.client.get(URL).content.decode()
        self.assertIn('name="viewport"', body)
        self.assertIn('data-label="Remaining"', body)
