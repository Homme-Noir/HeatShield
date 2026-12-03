"""The header menu builds itself from the sections that exist, so a new page never edits base.html.

Why: every UI PR (#12, #15, #16, #20) added its own link to base.html and they all conflicted there.
"""

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, SimpleTestCase

from core.context_processors import SECTIONS, navigation


class NavigationTests(SimpleTestCase):
    def build(self, *, staff, path="/"):
        request = RequestFactory().get(path)
        request.user = type("U", (), {"is_authenticated": True, "is_staff": staff})()
        request.resolver_match = None
        return navigation(request)["nav_sections"]

    def test_staff_see_every_section_that_exists_in_design_order(self):
        labels = [s["label"] for s in self.build(staff=True)]
        expected = [label for (_name, label, _staff, ns) in SECTIONS if self._exists(ns)]
        self.assertEqual(labels, expected)
        self.assertIn("Cooling centres", labels)
        self.assertIn("Support queue", labels)

    def test_non_staff_see_only_public_sections(self):
        self.assertEqual([s["label"] for s in self.build(staff=False)], ["Cooling centres"])

    def test_a_section_whose_page_does_not_exist_is_left_out(self):
        with self.settings(ROOT_URLCONF="core.test_navigation_urls"):
            self.assertEqual([s["label"] for s in self.build(staff=True)], [])

    def test_signed_out_users_get_no_sections(self):
        request = RequestFactory().get("/")
        request.user = AnonymousUser()
        self.assertEqual(navigation(request)["nav_sections"], [])

    @staticmethod
    def _exists(namespace):
        from django.urls import get_resolver

        return namespace in get_resolver().namespace_dict
