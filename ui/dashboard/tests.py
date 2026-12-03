"""Tests for the staff dashboard page (US07b): availability and request counts.

The API is never called: each test patches the functions in ``dashboard/client.py`` (as the
centres tests do) and checks what the page shows. The API tests in ``api/tests`` prove the
numbers themselves are right; these prove the page displays them and marks full or closed centres.
"""

from unittest import skip
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, TestCase

from core.api import ApiError
from dashboard import client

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
# Ids 7 to 9 so they can never be confused with centre ids 1 to 3 in the page's <option> tags.
REQUESTS = [
    {"id": 7, "requester_name": "Ada Okafor", "area": "North", "description": "Needs cooling", "status": "pending"},
    {"id": 8, "requester_name": "Ben Price", "area": "East", "description": "Needs water", "status": "in_progress"},
    {"id": 9, "requester_name": "Cara Lee", "area": "West", "description": "Already helped", "status": "completed"},
]


@patch("dashboard.views.client.request_counts", return_value=COUNTS)
@patch("dashboard.views.client.availability", return_value=AVAILABILITY)
class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)

    def setUp(self):
        self.client.force_login(self.user)
        patcher = patch("dashboard.views.client.support_requests", return_value=REQUESTS)
        patcher.start()
        self.addCleanup(patcher.stop)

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

    def test_counts_show_as_stat_cards(self, _availability, _counts):
        # Claude Design mockup (decision: Tobi, 3 Dec): counts as cards, outstanding in the heat colour.
        body = self.client.get(URL).content.decode()
        self.assertIn('<dl class="hs-stats"', body)
        self.assertInHTML(f'<div class="hs-stat heat"><dt>Outstanding</dt><dd>{COUNTS["outstanding"]}</dd></div>', body)
        self.assertInHTML(f'<div class="hs-stat"><dt>Completed</dt><dd>{COUNTS["completed"]}</dd></div>', body)
        self.assertInHTML(f'<div class="hs-stat"><dt>Total</dt><dd>{COUNTS["total"]}</dd></div>', body)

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


@patch("dashboard.views.client.request_counts", return_value=COUNTS)
@patch("dashboard.views.client.availability", return_value=AVAILABILITY)
@patch("dashboard.views.client.support_requests", return_value=REQUESTS)
class BookingFormTests(TestCase):
    """US07c criterion 1: create a booking from the dashboard."""

    BOOK_URL = "/dashboard/bookings/"

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)

    def setUp(self):
        self.client.force_login(self.user)

    def test_form_offers_only_open_requests(self, _requests, _availability, _counts):
        body = self.client.get(URL).content.decode()
        self.assertIn('<option value="7">', body)
        self.assertIn('<option value="8">', body)
        self.assertNotIn('<option value="9">', body)

    def test_form_offers_only_centres_that_can_take_a_booking(self, _requests, _availability, _counts):
        body = self.client.get(URL).content.decode()
        self.assertIn('<option value="1">', body)
        self.assertNotIn('<option value="2">', body)
        self.assertNotIn('<option value="3">', body)

    def test_form_is_protected_against_csrf(self, _requests, _availability, _counts):
        self.assertContains(self.client.get(URL), "csrfmiddlewaretoken")

    def test_no_open_requests_hides_the_form(self, requests, _availability, _counts):
        requests.return_value = [REQUESTS[2]]
        resp = self.client.get(URL)
        self.assertContains(resp, "No open requests to book.")
        self.assertNotContains(resp, 'name="support_request_id"')

    def test_no_bookable_centre_hides_the_form(self, _requests, availability, _counts):
        availability.return_value = AVAILABILITY[1:]
        resp = self.client.get(URL)
        self.assertContains(resp, "No centre has places left.")
        self.assertNotContains(resp, 'name="centre_id"')

    @patch("dashboard.views.client.create_booking", return_value={"id": 5, "status": "active"})
    def test_valid_booking_is_sent_to_the_api_and_confirmed(self, create, _requests, _availability, _counts):
        resp = self.client.post(self.BOOK_URL, {"support_request_id": "7", "centre_id": "1"}, follow=True)
        self.assertRedirects(resp, URL)
        create.assert_called_once_with(self.user, centre_id=1, support_request_id=7)
        self.assertContains(resp, "Booking saved.")

    @patch("dashboard.views.client.create_booking", side_effect=ApiError("Centre is full", 409))
    def test_refused_booking_shows_the_api_reason(self, _create, _requests, _availability, _counts):
        resp = self.client.post(self.BOOK_URL, {"support_request_id": "7", "centre_id": "1"}, follow=True)
        self.assertRedirects(resp, URL)
        self.assertContains(resp, "Booking not saved: Centre is full")

    @patch("dashboard.views.client.create_booking")
    def test_missing_or_non_numeric_choice_is_rejected_without_calling_the_api(
        self, create, _requests, _availability, _counts
    ):
        for data in ({}, {"support_request_id": "7"}, {"support_request_id": "seven", "centre_id": "1"}):
            resp = self.client.post(self.BOOK_URL, data, follow=True)
            self.assertContains(resp, "Choose a request and a centre.")
        create.assert_not_called()

    @patch("dashboard.views.client.create_booking", side_effect=ApiError("The HeatShield API is not reachable."))
    def test_api_down_shows_error_page(self, _create, _requests, _availability, _counts):
        resp = self.client.post(self.BOOK_URL, {"support_request_id": "7", "centre_id": "1"})
        self.assertContains(resp, "not reachable", status_code=503)

    def test_get_is_not_allowed(self, _requests, _availability, _counts):
        self.assertEqual(self.client.get(self.BOOK_URL).status_code, 405)

    def test_anonymous_is_sent_to_login(self, _requests, _availability, _counts):
        self.client.logout()
        resp = self.client.post(self.BOOK_URL, {"support_request_id": "7", "centre_id": "1"})
        self.assertRedirects(resp, f"/accounts/login/?next={self.BOOK_URL}", fetch_redirect_response=False)


class StatusFormTests(TestCase):
    """US07c criterion 2 (Kayode): change a request's status from the dashboard."""

    @skip("US07c criterion 2: Kayode's part. Remove this line and write the test, then the form.")
    def test_changing_status_saves_it_and_shows_it(self):
        # Suggested shape, mirroring BookingFormTests:
        #   POST /dashboard/requests/<id>/status/ with {"status": "completed"}
        #   -> client.update_status(user, request_id=<id>, status="completed") is called
        #   -> redirect to /dashboard/ with a "Status updated." message
        #   An invalid status or an ApiError shows a message and changes nothing.
        raise NotImplementedError


class StaffOnlyTests(TestCase):
    """Non-staff are refused before any API call (the nav does not link the dashboard for them)."""

    @classmethod
    def setUpTestData(cls):
        cls.volunteer = get_user_model().objects.create_user("vic", password="x" * 12)

    @patch("dashboard.views.client")
    def test_non_staff_get_403_and_no_api_call(self, api_client):
        self.client.force_login(self.volunteer)
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.assertEqual(
            self.client.post("/dashboard/bookings/", {"support_request_id": "7", "centre_id": "1"}).status_code, 403
        )
        self.assertEqual(api_client.mock_calls, [])


class ClientTests(SimpleTestCase):
    """``dashboard/client.py`` calls the right API paths (the API itself is never contacted)."""

    def setUp(self):
        self.user = AnonymousUser()

    @patch("dashboard.client.api.call", return_value=[])
    def test_availability_calls_get_availability(self, call):
        client.availability(self.user)
        call.assert_called_once_with("GET", "/availability", user=self.user)

    @patch("dashboard.client.api.call", return_value={})
    def test_request_counts_calls_the_counts_endpoint(self, call):
        client.request_counts(self.user)
        call.assert_called_once_with("GET", "/support-requests/counts", user=self.user)

    @patch("dashboard.client.api.call", return_value=[])
    def test_support_requests_lists_all_requests(self, call):
        client.support_requests(self.user)
        call.assert_called_once_with("GET", "/support-requests", user=self.user)

    @patch("dashboard.client.api.call", return_value={"id": 5})
    def test_create_booking_posts_both_ids(self, call):
        self.assertEqual(client.create_booking(self.user, centre_id=1, support_request_id=7), {"id": 5})
        call.assert_called_once_with(
            "POST", "/bookings", user=self.user, json={"centre_id": 1, "support_request_id": 7}
        )
