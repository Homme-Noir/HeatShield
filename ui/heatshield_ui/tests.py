import os
import subprocess
import sys
from pathlib import Path

from django.test import Client, TestCase

UI_DIR = Path(__file__).resolve().parent.parent


def manage_check(env):
    return subprocess.run([sys.executable, "manage.py", "check"], cwd=UI_DIR, env=env, capture_output=True, text=True)


class ProjectSecurityTests(TestCase):
    def test_security_headers(self):
        resp = self.client.get("/accounts/login/")
        self.assertEqual(resp["X-Frame-Options"], "DENY")
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(resp["Referrer-Policy"], "same-origin")

    def test_csrf_is_enforced(self):
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post("/accounts/login/", {"username": "a", "password": "b"}).status_code, 403)

    def test_production_settings_refuse_to_start_without_secrets(self):
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONDONTWRITEBYTECODE": "1"}
        bad = manage_check(env)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("HEATSHIELD_UI_SECRET", bad.stderr)
        dev_token = {**env, "HEATSHIELD_UI_SECRET": "s" * 40, "HEATSHIELD_SERVICE_TOKEN": "dev-service-token"}
        bad = manage_check(dev_token)
        self.assertIn("HEATSHIELD_SERVICE_TOKEN", bad.stderr)
        good_env = {**env, "HEATSHIELD_UI_SECRET": "s" * 40, "HEATSHIELD_SERVICE_TOKEN": "t" * 20}
        good = manage_check(good_env)
        self.assertEqual(good.returncode, 0, good.stderr)

    def test_no_unapplied_model_changes(self):
        result = subprocess.run(
            [sys.executable, "manage.py", "makemigrations", "--check", "--dry-run"],
            cwd=UI_DIR,
            env={**os.environ, "HEATSHIELD_ENV": "development"},
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
