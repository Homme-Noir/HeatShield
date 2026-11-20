import pytest
from flask_migrate import upgrade

from heatshield_api import Settings, create_app
from heatshield_api.features.centres import seed_centres

TOKEN = "test-service-token"


def headers(username="sam", role="staff", token=TOKEN):
    return {"HeatShield-Service-Token": token, "HeatShield-Actor": username, "HeatShield-Actor-Role": role}


@pytest.fixture
def app(tmp_path):
    """A fresh app on its own SQLite file, built by the real migrations, with seed data loaded."""
    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'test.sqlite3'}", service_token=TOKEN, testing=True))
    with app.app_context():
        upgrade()
        seed_centres()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def staff():
    return headers()


@pytest.fixture
def non_staff():
    return headers("vic", "non_staff")
