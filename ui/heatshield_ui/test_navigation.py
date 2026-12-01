"""The nav bar is built from each feature app's ``nav`` (heatshield_ui/context_processors.py)."""

from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase

from core.navigation import NavLink
from heatshield_ui.context_processors import nav_links

STAFF_PAGE = SimpleNamespace(nav=NavLink("Staff page", "centres:list", staff_only=True))
NO_NAV = SimpleNamespace()


def fake_urls(app):
    return {
        "accounts": NO_NAV,
        "centres": SimpleNamespace(nav=NavLink("Cooling centres", "centres:list")),
        "staffy": STAFF_PAGE,
    }[app]


@patch("heatshield_ui.context_processors.FEATURE_APPS", ("accounts", "centres", "staffy"))
@patch("heatshield_ui.context_processors.urls_module", side_effect=fake_urls)
class NavLinkTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user("sam", password="x" * 12, is_staff=True)
        cls.volunteer = get_user_model().objects.create_user("vic", password="x" * 12)

    def links_for(self, user):
        request = RequestFactory().get("/")
        request.user = user
        return nav_links(request)["nav_links"]

    def test_staff_see_every_link_in_list_order_and_apps_without_nav_add_none(self, _urls):
        self.assertEqual(self.links_for(self.staff), [("Cooling centres", "/"), ("Staff page", "/")])

    def test_non_staff_do_not_see_staff_only_links(self, _urls):
        self.assertEqual(self.links_for(self.volunteer), [("Cooling centres", "/")])

    def test_signed_out_users_see_no_links(self, urls):
        self.assertEqual(self.links_for(AnonymousUser()), [])
        urls.assert_not_called()

    def test_request_without_a_user_gets_no_links(self, _urls):
        self.assertEqual(nav_links(RequestFactory().get("/")), {"nav_links": []})


class NavBarRenderingTests(TestCase):
    @patch("centres.views.client.list_centres", return_value=[])
    def test_real_nav_shows_cooling_centres_when_signed_in(self, _list):
        self.client.force_login(get_user_model().objects.create_user("vic", password="x" * 12))
        self.assertContains(self.client.get("/"), '<a href="/">Cooling centres</a>', html=True)

    def test_login_page_has_no_feature_links(self):
        self.assertNotContains(self.client.get("/accounts/login/"), "Cooling centres")
