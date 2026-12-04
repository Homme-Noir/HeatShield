"""UI slice rules: an app imports only itself and `core`; only core/api.py uses `requests`."""

import ast
from pathlib import Path

from django.test import SimpleTestCase

UI = Path(__file__).resolve().parent.parent
APPS = ("accounts", "centres", "dashboard", "suggestions", "support_requests")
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
