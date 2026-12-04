"""Centre-closure change request: the Django screens (Sprint 2 Product Owner change).

Decisions (Tobi, 3 Dec 2026):
- Staff can close or reopen a centre from the centres list and from a centre's own page.
- Closing asks for confirmation first and says how many bookings will be flagged.
- Closing marks the centre's active bookings "needs_reassignment" (done by the API, built by Stephen).
  Reopening does not undo that; staff decide each booking.
- Staff reassign flagged bookings one at a time. The form offers only open centres with room and shows
  places left, e.g. "Elm Street Library (3 left)". Moving a booking makes it active again (API).
- Flagged bookings can also be cancelled.
- Non-staff see the list only, with no buttons. The API refuses them anyway.
"""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.api import ApiError

CENTRES = [
    {"id": 1, "name": "Elm Street Library", "area": "Central", "capacity": 15, "is_open": True},
    {"id": 2, "name": "Station Road Chapel", "area": "West", "capacity": 25, "is_open": False},
]
AVAILABILITY = [
    {"id": 1, "name": "Elm Street Library", "area": "Central", "capacity": 15, "is_open": True,
     "booked": 12, "remaining": 3, "can_book": True},
    {"id": 2, "name": "Station Road Chapel", "area": "West", "capacity": 25, "is_open": False,
     "booked": 0, "remaining": 25, "can_book": False},
    {"id": 3, "name": "Old Mill Youth Club", "area": "East", "capacity": 2, "is_open": True,
     "booked": 2, "remaining": 0, "can_book": False},
    {"id": 4, "name": "Riverside Community Hall", "area": "North", "capacity": 40, "is_open": True,
     "booked": 2, "remaining": 38, "can_book": True},
]  # fmt: skip
FLAGGED = [
    {"id": 71, "centre_id": 2, "support_request_id": 501, "status": "needs_reassignment", "created_by": "sam"},
    {"id": 72, "centre_id": 2, "support_request_id": 502, "status": "needs_reassignment", "created_by": "sam"},
]

CLIENT = "centres.views.client."


class StaffClosureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)

    def setUp(self):
        self.client.force_login(self.staff)

    # The centres list

    @patch(CLIENT + "list_centres", return_value=CENTRES)
    def test_list_offers_close_for_open_and_reopen_for_closed_centres(self, _m):
        body = self.client.get("/").content.decode()
        self.assertIn('href="/centres/1/close/"', body)
        self.assertIn('action="/centres/2/reopen/"', body)
        self.assertNotIn('href="/centres/2/close/"', body)

    @patch(CLIENT + "list_centres", return_value=CENTRES)
    def test_list_links_each_centre_to_its_page(self, _m):
        self.assertContains(self.client.get("/"), 'href="/centres/1/"')

    # Closing: confirm first

    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_close_asks_for_confirmation_and_says_how_many_bookings_will_be_flagged(self, _m):
        resp = self.client.get("/centres/1/close/")
        self.assertContains(resp, "Close Elm Street Library?")
        self.assertContains(resp, "12 active bookings will be flagged for reassignment")
        self.assertContains(resp, 'method="post"')

    @patch(CLIENT + "set_open")
    def test_confirming_closes_the_centre_and_goes_to_its_page(self, set_open):
        resp = self.client.post("/centres/1/close/")
        set_open.assert_called_once_with(self.staff, 1, False)
        self.assertRedirects(resp, "/centres/1/", fetch_redirect_response=False)

    @patch(CLIENT + "list_centres", return_value=CENTRES)
    @patch(CLIENT + "set_open", side_effect=ApiError("Centre not found", 404))
    def test_closing_an_unknown_centre_shows_the_refusal_on_the_list(self, *_m):
        resp = self.client.post("/centres/99/close/", follow=True)
        self.assertRedirects(resp, "/")
        self.assertContains(resp, "Centre not closed: Centre not found")

    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_confirm_page_for_unknown_centre_is_404(self, _m):
        self.assertEqual(self.client.get("/centres/99/close/").status_code, 404)

    # Reopening

    @patch(CLIENT + "set_open")
    def test_reopen_opens_the_centre(self, set_open):
        resp = self.client.post("/centres/2/reopen/")
        set_open.assert_called_once_with(self.staff, 2, True)
        self.assertRedirects(resp, "/centres/2/", fetch_redirect_response=False)

    def test_reopen_and_reassign_and_cancel_only_accept_post(self):
        for url in ("/centres/2/reopen/", "/centres/2/bookings/71/reassign/", "/centres/2/bookings/71/cancel/"):
            self.assertEqual(self.client.get(url).status_code, 405, url)

    # A centre's page: flagged bookings and reassignment

    @patch(CLIENT + "affected_bookings", return_value=FLAGGED)
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_centre_page_lists_bookings_needing_reassignment(self, _a, affected):
        resp = self.client.get("/centres/2/")
        self.assertContains(resp, "Station Road Chapel")
        self.assertContains(resp, "Booking #71")
        self.assertContains(resp, "Booking #72")
        affected.assert_called_once_with(self.staff, 2)

    @patch(CLIENT + "affected_bookings", return_value=FLAGGED)
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_reassign_offers_only_open_centres_with_room_and_shows_places_left(self, _a, _b):
        body = self.client.get("/centres/2/").content.decode()
        self.assertIn("Elm Street Library (3 left)", body)
        self.assertIn("Riverside Community Hall (38 left)", body)
        self.assertNotIn("Old Mill Youth Club (", body)  # full
        self.assertNotIn("Station Road Chapel (", body)  # closed, and it is this centre

    @patch(CLIENT + "affected_bookings", return_value=[])
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_centre_page_says_when_nothing_needs_reassignment(self, _a, _b):
        self.assertContains(self.client.get("/centres/2/"), "No bookings need reassignment")

    @patch(CLIENT + "affected_bookings", return_value=FLAGGED)
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_centre_page_offers_close_or_reopen(self, _a, _b):
        self.assertContains(self.client.get("/centres/2/"), 'action="/centres/2/reopen/"')
        self.assertContains(self.client.get("/centres/1/"), 'href="/centres/1/close/"')

    @patch(CLIENT + "reassign")
    def test_reassigning_moves_one_booking_and_returns_to_the_centre(self, reassign):
        resp = self.client.post("/centres/2/bookings/71/reassign/", {"centre_id": "1"})
        reassign.assert_called_once_with(self.staff, 71, 1)
        self.assertRedirects(resp, "/centres/2/", fetch_redirect_response=False)

    @patch(CLIENT + "affected_bookings", return_value=FLAGGED)
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    @patch(CLIENT + "reassign", side_effect=ApiError("Centre is full", 409))
    def test_reassign_refused_by_the_api_is_shown_as_a_message(self, *_m):
        resp = self.client.post("/centres/2/bookings/71/reassign/", {"centre_id": "1"}, follow=True)
        self.assertContains(resp, "Booking #71 not moved: Centre is full")

    @patch(CLIENT + "reassign")
    def test_reassign_without_a_valid_centre_is_refused_before_calling_the_api(self, reassign):
        for bad in ({}, {"centre_id": ""}, {"centre_id": "abc"}, {"centre_id": "-1"}):
            self.client.post("/centres/2/bookings/71/reassign/", bad)
        reassign.assert_not_called()

    @patch(CLIENT + "reassign")
    def test_malformed_centre_shows_not_a_valid_centre_without_calling_the_api(self, reassign):
        # Same defect Kayode found in #16: "\u00b2" passed isdigit() but crashed int().
        for bad in ("\u00b2", "\u0663", "0", "1.5", " 1", "1e3"):
            resp = self.client.post("/centres/2/bookings/71/reassign/", {"centre_id": bad})
            self.assertEqual(resp.status_code, 302, repr(bad))
        reassign.assert_not_called()

    @patch(CLIENT + "affected_bookings", return_value=FLAGGED)
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_malformed_centre_message(self, *_m):
        resp = self.client.post("/centres/2/bookings/71/reassign/", {"centre_id": "\u00b2"}, follow=True)
        self.assertContains(resp, "Booking #71 not moved: not a valid centre.")

    @patch(CLIENT + "affected_bookings", return_value=FLAGGED)
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_no_centre_chosen_still_asks_to_choose(self, *_m):
        resp = self.client.post("/centres/2/bookings/71/reassign/", {"centre_id": ""}, follow=True)
        self.assertContains(resp, "Booking #71 not moved: choose a centre.")

    @patch(CLIENT + "cancel_booking")
    def test_cancelling_a_flagged_booking(self, cancel):
        resp = self.client.post("/centres/2/bookings/72/cancel/")
        cancel.assert_called_once_with(self.staff, 72)
        self.assertRedirects(resp, "/centres/2/", fetch_redirect_response=False)

    @patch(CLIENT + "availability", side_effect=ApiError("The HeatShield API is not reachable."))
    def test_centre_page_when_api_is_down_is_503(self, _m):
        self.assertContains(self.client.get("/centres/2/"), "not reachable", status_code=503)

    @patch(CLIENT + "affected_bookings", return_value=[])
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_unknown_centre_page_is_404(self, *_m):
        self.assertEqual(self.client.get("/centres/99/").status_code, 404)

    @patch(CLIENT + "affected_bookings")
    @patch(CLIENT + "availability")
    def test_names_on_centre_page_are_escaped(self, availability, affected):
        availability.return_value = [{**AVAILABILITY[1], "name": "<script>alert(1)</script>"}]
        affected.return_value = []
        body = self.client.get("/centres/2/").content.decode()
        self.assertNotIn("<script>alert(1)</script>", body)


class NonStaffClosureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("vic", password="x" * 12)

    def setUp(self):
        self.client.force_login(self.user)

    @patch(CLIENT + "list_centres", return_value=CENTRES)
    def test_list_shows_no_close_or_reopen_buttons(self, _m):
        body = self.client.get("/").content.decode()
        self.assertNotIn("/close/", body)
        self.assertNotIn("/reopen/", body)

    @patch(CLIENT + "set_open")
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    def test_cannot_close_or_reopen(self, _a, set_open):
        self.assertEqual(self.client.get("/centres/1/close/").status_code, 403)
        self.assertEqual(self.client.post("/centres/1/close/").status_code, 403)
        self.assertEqual(self.client.post("/centres/2/reopen/").status_code, 403)
        set_open.assert_not_called()

    @patch(CLIENT + "reassign")
    @patch(CLIENT + "cancel_booking")
    def test_cannot_reassign_or_cancel(self, cancel, reassign):
        self.assertEqual(self.client.post("/centres/2/bookings/71/reassign/", {"centre_id": "1"}).status_code, 403)
        self.assertEqual(self.client.post("/centres/2/bookings/71/cancel/").status_code, 403)
        reassign.assert_not_called()
        cancel.assert_not_called()

    @patch(CLIENT + "list_centres", return_value=CENTRES)
    def test_centre_page_shows_details_without_bookings_or_buttons(self, _m):
        resp = self.client.get("/centres/2/")
        self.assertContains(resp, "Station Road Chapel")
        self.assertNotContains(resp, "reassign")
        self.assertNotContains(resp, "/reopen/")


class SignedOutClosureTests(TestCase):
    def test_closure_pages_send_signed_out_users_to_login(self):
        for url in ("/centres/1/", "/centres/1/close/"):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, url)
            self.assertIn("/accounts/login/", resp["Location"])


class ClosureApiCallTests(TestCase):
    """Pin the exact API calls, so the contract proposed to Stephen is checked in one place."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)

    @patch("centres.client.api.call")
    def test_each_client_function_sends_the_agreed_request(self, call):
        from centres import client

        cases = [
            (lambda: client.availability(self.staff), ("GET", "/availability"), {}),
            (lambda: client.set_open(self.staff, 2, False), ("PATCH", "/centres/2"), {"json": {"is_open": False}}),
            (lambda: client.set_open(self.staff, 2, True), ("PATCH", "/centres/2"), {"json": {"is_open": True}}),
            (
                lambda: client.affected_bookings(self.staff, 2),
                ("GET", "/bookings"),
                {"params": {"centre_id": 2, "status": "needs_reassignment"}},
            ),
            (lambda: client.reassign(self.staff, 71, 4), ("PATCH", "/bookings/71"), {"json": {"centre_id": 4}}),
            (
                lambda: client.cancel_booking(self.staff, 72),
                ("PATCH", "/bookings/72"),
                {"json": {"status": "cancelled"}},
            ),
        ]
        for fn, args, kwargs in cases:
            call.reset_mock()
            fn()
            call.assert_called_once_with(*args, user=self.staff, **kwargs)


class ClosureApiFailureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)

    def setUp(self):
        self.client.force_login(self.staff)

    @patch(CLIENT + "availability", side_effect=ApiError("The HeatShield API is not reachable."))
    def test_confirm_page_when_api_is_down_is_503(self, _m):
        self.assertContains(self.client.get("/centres/1/close/"), "not reachable", status_code=503)

    @patch(CLIENT + "affected_bookings", return_value=[])
    @patch(CLIENT + "availability", return_value=AVAILABILITY)
    @patch(CLIENT + "set_open", side_effect=ApiError("Centre is already open", 409))
    def test_reopen_refused_is_shown_as_a_message(self, *_m):
        resp = self.client.post("/centres/2/reopen/", follow=True)
        self.assertContains(resp, "Centre not reopened: Centre is already open")

    @patch(CLIENT + "list_centres", return_value=CENTRES)
    @patch(CLIENT + "cancel_booking", side_effect=ApiError("Booking not found", 404))
    def test_cancel_of_missing_booking_goes_back_to_the_list(self, *_m):
        resp = self.client.post("/centres/2/bookings/99/cancel/", follow=True)
        self.assertContains(resp, "Booking #99 not cancelled: Booking not found")

    @patch(CLIENT + "set_open", side_effect=ApiError("The HeatShield API is not reachable."))
    def test_close_when_api_is_down_is_503(self, _m):
        self.assertContains(self.client.post("/centres/1/close/"), "not reachable", status_code=503)
