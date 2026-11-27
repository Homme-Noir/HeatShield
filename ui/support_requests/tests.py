from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.api import ApiError
from support_requests import client
from support_requests.search import search_requests

SUPPORT_REQUESTS = [
    {
        "id": 1,
        "requester_name": "Test Resident A",
        "area": "North",
        "description": "Needs a cooling space",
        "status": "pending",
        "category": "cooling_support",
        "priority": "high",
    },
    {
        "id": 2,
        "requester_name": "Test Resident B",
        "area": "South",
        "description": "Requires a welfare check",
        "status": "in_progress",
        "category": "welfare_check",
        "priority": "medium",
    },
]


class SupportRequestSearchTests(SimpleTestCase):
    def test_search_matches_description(self):
        results = search_requests(SUPPORT_REQUESTS, "cooling")
        self.assertEqual(results, [SUPPORT_REQUESTS[0]])

    def test_search_is_case_insensitive(self):
        results = search_requests(SUPPORT_REQUESTS, "COOLING")
        self.assertEqual(results, [SUPPORT_REQUESTS[0]])

    def test_search_matches_requester_name(self):
        results = search_requests(SUPPORT_REQUESTS, "Resident B")
        self.assertEqual(results, [SUPPORT_REQUESTS[1]])

    def test_search_matches_area(self):
        results = search_requests(SUPPORT_REQUESTS, "North")
        self.assertEqual(results, [SUPPORT_REQUESTS[0]])

    def test_empty_keyword_returns_all_requests(self):
        results = search_requests(SUPPORT_REQUESTS, "")
        self.assertEqual(results, SUPPORT_REQUESTS)

    def test_search_ignores_surrounding_whitespace(self):
        results = search_requests(SUPPORT_REQUESTS, "  cooling  ")
        self.assertEqual(results, [SUPPORT_REQUESTS[0]])

    def test_no_matching_requests(self):
        results = search_requests(SUPPORT_REQUESTS, "unmatched")
        self.assertEqual(results, [])

    def test_search_with_empty_request_list(self):
        results = search_requests([], "cooling")
        self.assertEqual(results, [])


class SupportRequestClientTests(SimpleTestCase):
    def setUp(self):
        self.user = AnonymousUser()

    @patch("support_requests.client.api.call")
    def test_list_support_requests(self, mock_call):
        mock_call.return_value = SUPPORT_REQUESTS

        results = client.list_support_requests(self.user)

        self.assertEqual(results, SUPPORT_REQUESTS)
        mock_call.assert_called_once_with(
            "GET",
            "/support-requests",
            user=self.user,
            params={},
        )

    @patch("support_requests.client.api.call")
    def test_list_support_requests_with_filters(self, mock_call):
        filters = {
            "category": "cooling_support",
            "status": "pending",
            "priority": "high",
            "area": "North",
        }

        mock_call.return_value = [SUPPORT_REQUESTS[0]]

        results = client.list_support_requests(self.user, filters=filters)

        self.assertEqual(results, [SUPPORT_REQUESTS[0]])
        mock_call.assert_called_once_with(
            "GET",
            "/support-requests",
            user=self.user,
            params=filters,
        )

    @patch("support_requests.client.api.call")
    def test_get_individual_support_request(self, mock_call):
        mock_call.return_value = SUPPORT_REQUESTS[0]

        result = client.get_support_request(self.user, 1)

        self.assertEqual(result, SUPPORT_REQUESTS[0])
        mock_call.assert_called_once_with(
            "GET",
            "/support-requests/1",
            user=self.user,
        )


class SupportRequestViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            "coordinator_test",
            password="test-password-123",
            is_staff=True,
        )
        cls.non_staff = get_user_model().objects.create_user(
            "volunteer_test",
            password="test-password-123",
        )

    def setUp(self):
        self.client.force_login(self.staff)
        self.list_url = reverse("support_requests:list")
        self.detail_url = reverse("support_requests:detail", args=[1])

    @patch(
        "support_requests.views.client.list_support_requests",
        return_value=SUPPORT_REQUESTS,
    )
    def test_staff_can_view_support_queue(self, mock_list):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Resident A")
        self.assertContains(response, "Test Resident B")
        mock_list.assert_called_once_with(self.staff, filters={})

    @patch(
        "support_requests.views.client.list_support_requests",
        return_value=SUPPORT_REQUESTS,
    )
    def test_keyword_search_returns_matching_request(self, _mock):
        response = self.client.get(self.list_url, {"q": "cooling"})

        self.assertContains(response, "Test Resident A")
        self.assertNotContains(response, "Test Resident B")

    @patch(
        "support_requests.views.client.list_support_requests",
        return_value=SUPPORT_REQUESTS,
    )
    def test_keyword_search_with_no_matches(self, _mock):
        response = self.client.get(self.list_url, {"q": "nonexistent"})

        self.assertContains(response, "No matching support requests found.")

    @patch(
        "support_requests.views.client.list_support_requests",
        return_value=[SUPPORT_REQUESTS[0]],
    )
    def test_combined_filters_and_keyword(self, mock_list):
        filters = {
            "category": "cooling_support",
            "status": "pending",
            "priority": "high",
            "area": "North",
        }

        response = self.client.get(self.list_url, {**filters, "q": "cooling"})

        self.assertContains(response, "Test Resident A")
        self.assertNotContains(response, "Test Resident B")
        mock_list.assert_called_once_with(self.staff, filters=filters)

    @patch(
        "support_requests.views.client.get_support_request",
        return_value=SUPPORT_REQUESTS[0],
    )
    def test_staff_can_view_request_details(self, mock_get):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Resident A")
        self.assertContains(response, SUPPORT_REQUESTS[0]["description"])
        mock_get.assert_called_once_with(self.staff, 1)

    def test_anonymous_user_redirected_to_login(self):
        self.client.logout()

        response = self.client.get(self.list_url)

        self.assertRedirects(
            response,
            f"/accounts/login/?next={self.list_url}",
            fetch_redirect_response=False,
        )

    @patch("support_requests.views.client.list_support_requests")
    def test_non_staff_cannot_access_queue(self, mock_list):
        self.client.force_login(self.non_staff)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, 403)
        mock_list.assert_not_called()

    @patch("support_requests.views.client.get_support_request")
    def test_non_staff_cannot_access_details(self, mock_get):
        self.client.force_login(self.non_staff)

        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 403)
        mock_get.assert_not_called()

    @patch(
        "support_requests.views.client.get_support_request",
        side_effect=ApiError("Support request not found.", 404),
    )
    def test_missing_request_returns_404(self, _mock):
        response = self.client.get(self.detail_url)

        self.assertContains(response, "Support request not found.", status_code=404)

    @patch(
        "support_requests.views.client.list_support_requests",
        side_effect=ApiError("The HeatShield API is not reachable."),
    )
    def test_api_unavailable_returns_503(self, _mock):
        response = self.client.get(self.list_url)

        self.assertContains(response, "not reachable", status_code=503)
