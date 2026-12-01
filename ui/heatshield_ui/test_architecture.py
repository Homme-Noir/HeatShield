"""UI slice rules: an app imports only itself and `core`; only core/api.py uses `requests`."""

import ast
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase

from heatshield_ui.features import FEATURE_APPS, find_feature_apps, urls_module

UI = Path(__file__).resolve().parent.parent
APPS = FEATURE_APPS
OURS = ("core", *APPS)


def imports_in(source: str) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


def source_files(app: str):
    for path in sorted((UI / app).rglob("*.py")):
        if path.name != "tests.py" and not path.name.startswith("test_") and "migrations" not in path.parts:
            yield path


class ArchitectureTests(SimpleTestCase):
    def test_apps_import_only_themselves_and_core(self):
        for app in OURS:
            allowed = {app, "core"}
            bad = [
                f"{p.name}: {m}"
                for p in source_files(app)
                for m in imports_in(p.read_text())
                if m in OURS and m not in allowed
            ]
            self.assertEqual(bad, [], app)

    def test_only_core_api_uses_requests(self):
        bad = [
            str(p.relative_to(UI))
            for app in OURS
            for p in source_files(app)
            if "requests" in imports_in(p.read_text()) and p.relative_to(UI).as_posix() != "core/api.py"
        ]
        self.assertEqual(bad, [])

    def test_checker(self):
        self.assertEqual(imports_in("from centres import client\nimport requests.adapters"), {"centres", "requests"})


class FeatureRegistryTests(SimpleTestCase):
    """UI feature apps are found from their folders, not listed by hand (ADR-013)."""

    def test_finds_folders_with_urls_and_skips_core_and_the_project(self):
        self.assertIn("centres", FEATURE_APPS)
        self.assertIn("accounts", FEATURE_APPS)
        self.assertNotIn("core", FEATURE_APPS)
        self.assertNotIn("heatshield_ui", FEATURE_APPS)
        self.assertEqual(list(FEATURE_APPS), sorted(FEATURE_APPS))

    def test_a_new_folder_with_urls_is_picked_up(self):
        with TemporaryDirectory() as tmp:
            for name in ("zeta", "alpha", "core", "notes"):
                (Path(tmp) / name).mkdir()
            for name in ("zeta", "alpha", "core"):
                (Path(tmp) / name / "urls.py").write_text("")
            self.assertEqual(find_feature_apps(Path(tmp)), ("alpha", "zeta"))

    def test_every_app_declares_its_name_and_prefix(self):
        for app in FEATURE_APPS:
            urls = urls_module(app)
            self.assertEqual(urls.app_name, app, app)
            self.assertIsInstance(urls.url_prefix, str, app)
            self.assertTrue(urls.url_prefix == "" or urls.url_prefix.endswith("/"), app)

    def test_prefixes_do_not_clash(self):
        prefixes = [urls_module(app).url_prefix for app in FEATURE_APPS]
        self.assertEqual(len(prefixes), len(set(prefixes)))

    def test_every_feature_app_is_installed(self):
        from django.conf import settings

        self.assertEqual([a for a in settings.INSTALLED_APPS if a in FEATURE_APPS], list(FEATURE_APPS))
