"""Tests for the AI suggestions review page (US08b page, using the US08c decision API).

The API is never called: the view tests patch ``suggestions/client.py`` (as the centres and
dashboard tests do) and check what the page shows and sends. The API tests in ``api/tests`` prove
the decisions themselves (booking re-check, audit trail, a decided suggestion cannot change).
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.urls import NoReverseMatch
from django.test import SimpleTestCase, TestCase, override_settings

from core.api import ApiError
from suggestions import client

URL = "/suggestions/"

SUGGESTION = {
    "id": 4,
    "support_request_id": 7,
    "summary": "Older resident without cooling",
    "category": "cooling_support",
    "priority": "high",
    "priority_type": "operational",
    "rationale": "Mentions no fan and a hot flat",
    "support_option": "Cooling centre place",
    "missing_fields": ["phone"],
    "centre_id": 1,
    "provenance": "authored_fixture",
    "source_label": "Authored fixture (mock adapter, not real AI output)",
    "ai_generated": True,
    "status": "pending",
}
REQUESTS = [
    {
        "id": 7,
        "requester_name": "Test Resident A",
        "area": "North",
        "description": "No fan, flat is hot",
        "status": "pending",
    },
    {
        "id": 8,
        "requester_name": "Test Resident B",
        "area": "South",
        "description": "Needs a check",
        "status": "in_progress",
    },
    {"id": 9, "requester_name": "Test Resident C", "area": "East", "description": "Done", "status": "completed"},
]
CENTRES = [
    {"id": 1, "name": "Riverside Community Hall", "area": "North", "capacity": 40, "is_open": True},
    {"id": 2, "name": "Station Road Chapel", "area": "West", "capacity": 25, "is_open": False},
]


class StaffTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)
        cls.non_staff = get_user_model().objects.create_user("vic", password="x" * 12)

    def setUp(self):
        self.client.force_login(self.user)


@patch("suggestions.views.client.centres", return_value=CENTRES)
@patch("suggestions.views.client.support_requests", return_value=REQUESTS)
@patch("suggestions.views.client.pending_suggestions", return_value=[SUGGESTION])
class ReviewPageTests(StaffTestCase):
    def test_each_suggestion_is_a_card_with_the_ai_badge(self, *_):
        # Claude Design mockup (decision: Tobi, 3 Dec): card layout and a visible AI badge.
        body = self.client.get(URL).content.decode()
        self.assertIn('<section class="suggestion hs-card"', body)
        self.assertIn('<span class="hs-ai"><strong>AI-generated, not confirmed.</strong></span>', body)

    def test_shows_pending_suggestion_labelled_as_ai_and_unconfirmed(self, *_):
        resp = self.client.get(URL)
        self.assertContains(resp, "Suggestion #4 for request #7")
        self.assertContains(resp, "AI-generated, not confirmed.")
        self.assertContains(resp, "Authored fixture (mock adapter, not real AI output)")
        self.assertContains(resp, "Older resident without cooling")
        self.assertContains(resp, "Priority (operational)")

    def test_shows_the_request_centre_name_and_missing_fields(self, *_):
        resp = self.client.get(URL)
        self.assertContains(resp, "Test Resident A (North). No fan, flat is hot")
        self.assertContains(resp, "<td>Riverside Community Hall</td>", html=True)
        self.assertContains(resp, "Missing information")

    def test_edit_form_starts_on_the_suggested_values(self, *_):
        body = self.client.get(URL).content.decode()
        self.assertIn('<option value="cooling_support" selected>', body)
        self.assertIn('<option value="high" selected>', body)
        self.assertIn('<option value="1" selected>', body)
        self.assertIn("Station Road Chapel (closed)", body)

    def test_triage_form_offers_open_requests_without_a_pending_suggestion(self, *_):
        body = self.client.get(URL).content.decode()
        self.assertNotIn('<option value="7">', body)  # already has suggestion #4
        self.assertIn('<option value="8">', body)
        self.assertNotIn('<option value="9">', body)  # completed

    def test_empty_states(self, pending, requests, _centres):
        pending.return_value = []
        requests.return_value = [REQUESTS[2]]
        resp = self.client.get(URL)
        self.assertContains(resp, "No suggestions are waiting for review.")
        self.assertContains(resp, "Every open request already has a suggestion")

    def test_suggestion_without_centre_or_known_request(self, pending, *_):
        pending.return_value = [{**SUGGESTION, "support_request_id": 99, "centre_id": None, "missing_fields": []}]
        resp = self.client.get(URL)
        self.assertContains(resp, "<td>None</td>", html=True)
        self.assertNotContains(resp, "Missing information")
        self.assertContains(resp, '<option value="" selected>No booking</option>', html=True)

    def test_ai_text_is_escaped(self, pending, *_):
        pending.return_value = [{**SUGGESTION, "summary": "<script>alert(1)</script>"}]
        body = self.client.get(URL).content.decode()
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)

    def test_every_form_has_csrf_protection(self, *_):
        # Triage, approve, edit and reject, plus the sign-out form in the nav.
        self.assertContains(self.client.get(URL), "csrfmiddlewaretoken", count=5)

    def test_api_down_shows_error_page(self, pending, *_):
        pending.side_effect = ApiError("The HeatShield API is not reachable.")
        self.assertContains(self.client.get(URL), "not reachable", status_code=503)

    def test_nav_link_is_shown_to_staff(self, *_):
        self.assertContains(self.client.get(URL), 'href="/suggestions/"')

    @patch("centres.views.client.list_centres", return_value=[])
    def test_non_staff_is_refused_and_has_no_nav_link(self, *_):
        self.client.force_login(self.non_staff)
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.assertNotContains(self.client.get("/"), 'href="/suggestions/"')

    def test_anonymous_is_sent_to_login(self, *_):
        self.client.logout()
        self.assertRedirects(self.client.get(URL), f"/accounts/login/?next={URL}", fetch_redirect_response=False)


class DecisionTests(StaffTestCase):
    def setUp(self):
        super().setUp()
        # Each decision redirects back to the review page, which reads these.
        for name, value in (("pending_suggestions", []), ("support_requests", REQUESTS), ("centres", CENTRES)):
            patcher = patch(f"suggestions.views.client.{name}", return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    @patch("suggestions.views.client.approve", return_value={**SUGGESTION, "status": "approved", "booking": {"id": 3}})
    def test_approve_sends_the_decision_and_confirms_the_booking(self, approve):
        resp = self.client.post(f"{URL}4/approve/", follow=True)
        self.assertRedirects(resp, URL)
        approve.assert_called_once_with(self.user, 4)
        self.assertContains(resp, "Suggestion #4 approved and a place was booked.")

    @patch("suggestions.views.client.approve", side_effect=ApiError("Centre is full", 409))
    def test_refused_approval_shows_the_api_reason(self, _approve):
        resp = self.client.post(f"{URL}4/approve/", follow=True)
        self.assertContains(resp, "Approval not saved: Centre is full")

    @patch("suggestions.views.client.approve", side_effect=ApiError("Suggestion has already been decided", 409))
    def test_double_decision_shows_a_message(self, _approve):
        resp = self.client.post(f"{URL}4/approve/", follow=True)
        self.assertContains(resp, "Suggestion has already been decided")

    @patch("suggestions.views.client.edit", return_value={**SUGGESTION, "status": "edited", "booking": None})
    def test_edit_without_centre_confirms_without_booking(self, edit):
        data = {"category": "welfare_check", "priority": "medium", "centre_id": ""}
        resp = self.client.post(f"{URL}4/edit/", data, follow=True)
        edit.assert_called_once_with(self.user, 4, category="welfare_check", priority="medium", centre_id=None)
        self.assertContains(resp, "Suggestion #4 confirmed with your changes.")

    @patch("suggestions.views.client.edit", return_value={**SUGGESTION, "status": "edited", "booking": {"id": 2}})
    def test_edit_with_centre_sends_its_id(self, edit):
        data = {"category": "other", "priority": "low", "centre_id": "1"}
        resp = self.client.post(f"{URL}4/edit/", data, follow=True)
        edit.assert_called_once_with(self.user, 4, category="other", priority="low", centre_id=1)
        self.assertContains(resp, "and a place was booked")

    @patch("suggestions.views.client.edit", side_effect=ApiError("Centre is closed", 409))
    def test_refused_edit_shows_the_api_reason(self, _edit):
        data = {"category": "other", "priority": "low", "centre_id": "2"}
        self.assertContains(self.client.post(f"{URL}4/edit/", data, follow=True), "Edit not saved: Centre is closed")

    @patch("suggestions.views.client.edit")
    def test_invalid_edit_is_rejected_without_calling_the_api(self, edit):
        for data in (
            {},
            {"category": "made_up", "priority": "low", "centre_id": ""},
            {"category": "other", "priority": "urgent", "centre_id": ""},
        ):
            resp = self.client.post(f"{URL}4/edit/", data, follow=True)
            self.assertContains(resp, "Choose a category, a priority and a centre")
        edit.assert_not_called()

    @patch("suggestions.views.client.edit")
    def test_malformed_centre_is_rejected_without_calling_the_api(self, edit):
        # Review of #16 (Kayode): "\u00b2" passed isdigit() but crashed int(). Decision (Tobi): a specific message.
        for bad in ("\u00b2", "\u0663", "0", "-3", "1.5", " 1", "one", "1e3"):
            resp = self.client.post(
                f"{URL}4/edit/", {"category": "other", "priority": "low", "centre_id": bad}, follow=True
            )
            self.assertEqual(resp.status_code, 200, repr(bad))
            self.assertContains(resp, "Not a valid centre")
        edit.assert_not_called()

    @patch("suggestions.views.client.reject", return_value={**SUGGESTION, "status": "rejected"})
    def test_reject_sends_the_trimmed_reason(self, reject):
        resp = self.client.post(f"{URL}4/reject/", {"reason": "  Wrong area  "}, follow=True)
        reject.assert_called_once_with(self.user, 4, reason="Wrong area")
        self.assertContains(resp, "Suggestion #4 rejected. The request was not changed.")

    @patch("suggestions.views.client.reject", side_effect=ApiError("Suggestion not found", 404))
    def test_reject_unknown_suggestion_shows_a_message(self, _reject):
        self.assertContains(
            self.client.post(f"{URL}99/reject/", follow=True), "Rejection not saved: Suggestion not found"
        )

    @patch("suggestions.views.client.reject", side_effect=ApiError("The HeatShield API is not reachable."))
    def test_api_down_on_decision_shows_error_page(self, _reject):
        self.assertContains(self.client.post(f"{URL}4/reject/"), "not reachable", status_code=503)

    @patch("suggestions.views.client.request_suggestion", return_value=SUGGESTION)
    def test_triage_asks_for_a_suggestion(self, create):
        resp = self.client.post(f"{URL}triage/", {"support_request_id": "8"}, follow=True)
        create.assert_called_once_with(self.user, support_request_id=8)
        self.assertContains(resp, "AI suggestion added for request #8.")

    @patch("suggestions.views.client.request_suggestion")
    def test_triage_without_a_request_is_rejected(self, create):
        for data in ({}, {"support_request_id": "eight"}):
            self.assertContains(self.client.post(f"{URL}triage/", data, follow=True), "Choose a request.")
        create.assert_not_called()

    @patch("suggestions.views.client.request_suggestion", side_effect=ApiError("Support request not found", 404))
    def test_triage_refusal_shows_a_message(self, _create):
        resp = self.client.post(f"{URL}triage/", {"support_request_id": "99"}, follow=True)
        self.assertContains(resp, "Suggestion not saved: Support request not found")

    @patch("suggestions.views.client.request_suggestion", side_effect=ApiError("AI service failed", 500))
    def test_triage_failure_says_ai_is_unavailable_and_staff_can_continue(self, _create):
        """US10a criterion 2: a failed triage is not an error page; staff are told to carry on by hand."""
        resp = self.client.post(f"{URL}triage/", {"support_request_id": "8"}, follow=True)
        self.assertRedirects(resp, URL)
        self.assertContains(resp, "AI suggestions are unavailable right now.")
        self.assertContains(resp, "You can still change the request&#x27;s status and book a place manually")
        self.assertNotContains(resp, "not reachable")

    @patch("suggestions.views.client.request_suggestion", side_effect=ApiError("Service unavailable", None))
    def test_api_down_during_triage_also_says_ai_is_unavailable(self, _create):
        resp = self.client.post(f"{URL}triage/", {"support_request_id": "8"}, follow=True)
        self.assertContains(resp, "AI suggestions are unavailable right now.")

    @patch("suggestions.views.reverse", return_value="/dashboard-stand-in/")
    @patch("suggestions.views.client.request_suggestion", side_effect=ApiError("AI service failed", 502))
    def test_ai_unavailable_message_links_to_the_dashboard_when_it_exists(self, _create, _reverse):
        resp = self.client.post(f"{URL}triage/", {"support_request_id": "8"}, follow=True)
        self.assertContains(resp, 'on the <a href="/dashboard-stand-in/" class="ai-unavailable-link">dashboard</a>.')

    @patch("suggestions.views.reverse", side_effect=NoReverseMatch)
    @patch("suggestions.views.client.request_suggestion", side_effect=ApiError("AI service failed", 502))
    def test_without_a_dashboard_the_message_has_no_link(self, _create, _reverse):
        resp = self.client.post(f"{URL}triage/", {"support_request_id": "8"}, follow=True)
        self.assertContains(resp, "book a place manually.")
        self.assertNotContains(resp, "ai-unavailable-link")

    def test_decisions_need_post(self):
        for path in ("triage/", "4/approve/", "4/edit/", "4/reject/"):
            self.assertEqual(self.client.get(URL + path).status_code, 405, path)

    @patch("suggestions.views.client.approve")
    def test_non_staff_cannot_decide(self, approve):
        self.client.force_login(self.non_staff)
        for path in ("triage/", "4/approve/", "4/edit/", "4/reject/"):
            self.assertEqual(self.client.post(URL + path).status_code, 403, path)
        approve.assert_not_called()


class ClientTests(SimpleTestCase):
    """``suggestions/client.py`` calls the right API paths with the right bodies."""

    def setUp(self):
        self.user = AnonymousUser()

    @patch("suggestions.client.api.call", return_value=[])
    def test_reads(self, call):
        client.pending_suggestions(self.user)
        call.assert_called_with("GET", "/suggestions", user=self.user, params={"status": "pending"})
        client.support_requests(self.user)
        call.assert_called_with("GET", "/support-requests", user=self.user)
        client.centres(self.user)
        call.assert_called_with("GET", "/centres", user=self.user)

    @patch("suggestions.client.api.call", return_value={})
    def test_writes(self, call):
        client.request_suggestion(self.user, support_request_id=7)
        call.assert_called_with("POST", "/suggestions", user=self.user, json={"support_request_id": 7})
        client.approve(self.user, 4)
        call.assert_called_with("POST", "/suggestions/4/approve", user=self.user)
        client.edit(self.user, 4, category="other", priority="low", centre_id=None)
        call.assert_called_with(
            "POST",
            "/suggestions/4/edit",
            user=self.user,
            json={"category": "other", "priority": "low", "centre_id": None},
        )

    @patch("suggestions.client.api.call", return_value={})
    def test_reject_sends_a_reason_only_when_given(self, call):
        client.reject(self.user, 4, reason="Wrong area")
        call.assert_called_with("POST", "/suggestions/4/reject", user=self.user, json={"reason": "Wrong area"})
        client.reject(self.user, 4, reason="")
        call.assert_called_with("POST", "/suggestions/4/reject", user=self.user, json=None)
