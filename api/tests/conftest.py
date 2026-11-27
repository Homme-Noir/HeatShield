import pytest
from booking_helpers import centre_id, new_support_request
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


# Shared booking fixtures (moved from test_bookings.py so US07b tests can use them too)


@pytest.fixture
def support_request_id(client, staff):
    """Create a support request to attach bookings to, and return its id."""
    return new_support_request(client, staff)


@pytest.fixture
def riverside(client, staff):
    """The id of an open centre with plenty of space (40 places)."""
    return centre_id(client, staff, "Riverside Community Hall")


@pytest.fixture
def old_mill(client, staff):
    """The id of an open centre with only two places, so it is quick to fill."""
    return centre_id(client, staff, "Old Mill Youth Club")


@pytest.fixture
def chapel(client, staff):
    """The id of the closed seed centre."""
    return centre_id(client, staff, "Station Road Chapel")
