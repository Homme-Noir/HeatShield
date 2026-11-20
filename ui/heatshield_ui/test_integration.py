"""Real HTTP between Django and a live Flask app, with real migrations and seed data. No mocks.
If the API and the UI drift apart (paths, headers, token), this is where it shows."""

import logging
import sys
import tempfile
import threading
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "api"))
from flask_migrate import upgrade

from heatshield_api import Settings, create_app
from heatshield_api.features.centres import seed_centres

TOKEN = "integration-token-123456"


class LiveApiTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        cls._tmp = tempfile.TemporaryDirectory()
        url = f"sqlite:///{Path(cls._tmp.name) / 'i.sqlite3'}"
        app = create_app(Settings(database_url=url, service_token=TOKEN, testing=True))
        with app.app_context():
            upgrade()
            seed_centres()
        cls._server = make_server("127.0.0.1", 0, app, threaded=True)
        cls._thread = threading.Thread(target=cls._server.serve_forever, daemon=True)
        cls._thread.start()
        cls.api_url = f"http://127.0.0.1:{cls._server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls._server.shutdown()
        cls._thread.join(timeout=5)
        cls._tmp.cleanup()
        super().tearDownClass()

    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user("vic", password="x" * 12))

    def test_signed_in_user_sees_seeded_centres_through_real_http(self):
        with override_settings(HEATSHIELD_UI_API_URL=self.api_url, HEATSHIELD_SERVICE_TOKEN=TOKEN):
            resp = self.client.get("/")
        self.assertContains(resp, "Riverside Community Hall")
        self.assertContains(resp, "Closed")

    def test_wrong_service_token_shows_an_error_not_data(self):
        with override_settings(HEATSHIELD_UI_API_URL=self.api_url, HEATSHIELD_SERVICE_TOKEN="wrong-token-1234567"):
            resp = self.client.get("/")
        self.assertEqual(resp.status_code, 503)
        self.assertNotContains(resp, "Riverside Community Hall", status_code=503)
