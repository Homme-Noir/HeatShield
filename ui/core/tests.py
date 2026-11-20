from unittest.mock import MagicMock, patch

import requests
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase, override_settings

from core import api
from core.api import ApiError
from core.responses import api_error_page


def reply(status=200, body=None):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = body if body is not None else {}
    return resp


@override_settings(HEATSHIELD_UI_API_URL="http://api.test/", HEATSHIELD_SERVICE_TOKEN="tok")
class ApiCallTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.staff = users.create_user("sam", password="x" * 12, is_staff=True)
        cls.user = users.create_user("vic", password="x" * 12)

    @patch("core.api.requests.request")
    def test_sends_token_actor_and_role(self, req):
        req.return_value = reply(200, [])
        api.call("GET", "/centres", user=self.staff)
        args, kwargs = req.call_args
        self.assertEqual(args, ("GET", "http://api.test/centres"))
        expected = {"HeatShield-Service-Token": "tok", "HeatShield-Actor": "sam", "HeatShield-Actor-Role": "staff"}
        self.assertEqual(kwargs["headers"], expected)
        self.assertEqual(kwargs["timeout"], (3, 5))
        api.call("GET", "/centres", user=self.user)
        self.assertEqual(req.call_args.kwargs["headers"]["HeatShield-Actor-Role"], "non_staff")

    @patch("core.api.requests.request")
    def test_anonymous_user_never_calls_the_api(self, req):
        with self.assertRaises(ApiError):
            api.call("GET", "/centres", user=AnonymousUser())
        req.assert_not_called()

    @patch("core.api.requests.request", side_effect=requests.ConnectionError)
    def test_unreachable(self, _req):
        with self.assertRaises(ApiError) as ctx:
            api.call("GET", "/centres", user=self.user)
        self.assertIsNone(ctx.exception.status)

    @patch("core.api.requests.request", side_effect=requests.Timeout)
    def test_timeout(self, _req):
        with self.assertRaises(ApiError):
            api.call("GET", "/centres", user=self.user)

    @patch("core.api.requests.request")
    def test_error_message_and_status_are_kept(self, req):
        req.return_value = reply(409, {"error": "centre is full"})
        with self.assertRaises(ApiError) as ctx:
            api.call("POST", "/bookings", user=self.staff)
        self.assertEqual((ctx.exception.status, str(ctx.exception)), (409, "centre is full"))

    @patch("core.api.requests.request")
    def test_unreadable_and_odd_error_bodies(self, req):
        bad = reply(200)
        bad.json.side_effect = ValueError
        req.return_value = bad
        with self.assertRaises(ApiError):
            api.call("GET", "/centres", user=self.user)
        req.return_value = reply(500, ["odd"])
        with self.assertRaises(ApiError) as ctx:
            api.call("GET", "/centres", user=self.user)
        self.assertEqual(ctx.exception.status, 500)


class ErrorPageTests(TestCase):
    def test_status_mapping(self):
        request = RequestFactory().get("/")
        cases = {None: 503, 401: 503, 500: 503, 502: 503, 403: 403, 404: 404, 400: 400, 409: 400}
        for api_status, page_status in cases.items():
            with self.subTest(api_status=api_status):
                self.assertEqual(api_error_page(request, ApiError("m", api_status)).status_code, page_status)
