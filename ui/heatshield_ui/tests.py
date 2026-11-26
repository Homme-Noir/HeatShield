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


def settings_values(env, expression):
    code = "import heatshield_ui.settings as s; print(" + expression + ")"
    result = subprocess.run([sys.executable, "-c", code], cwd=UI_DIR, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


class HttpsSettingsTests(TestCase):
    base = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "HEATSHIELD_UI_SECRET": "s" * 40,
        "HEATSHIELD_SERVICE_TOKEN": "t" * 20,
    }
    expression = "s.SECURE_SSL_REDIRECT, s.SECURE_HSTS_SECONDS, s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE"

    def test_production_redirects_to_https_and_sends_hsts(self):
        self.assertEqual(settings_values(self.base, self.expression), "True 3600 True True")

    def test_development_allows_plain_http(self):
        env = {**self.base, "HEATSHIELD_ENV": "development"}
        self.assertEqual(settings_values(env, self.expression), "False 0 False False")

    def test_proxy_header_is_trusted_only_when_asked(self):
        self.assertEqual(settings_values(self.base, "hasattr(s, 'SECURE_PROXY_SSL_HEADER')"), "False")
        env = {**self.base, "HEATSHIELD_UI_BEHIND_PROXY": "1"}
        self.assertEqual(settings_values(env, "s.SECURE_PROXY_SSL_HEADER"), "('HTTP_X_FORWARDED_PROTO', 'https')")
