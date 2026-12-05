import weakref

import pytest
from booking_helpers import centre_id, new_support_request
from flask_migrate import upgrade
from sqlalchemy import event
from sqlalchemy.engine import Engine

from heatshield_api import Settings, create_app
from heatshield_api.features.centres import seed_centres
from heatshield_api.shared.db import db

TOKEN = "test-service-token"


def headers(username="sam", role="staff", token=TOKEN):
    return {"HeatShield-Service-Token": token, "HeatShield-Actor": username, "HeatShield-Actor-Role": role}


#: Every database engine a test opens, so its SQLite connections can be closed afterwards.
_engines: "weakref.WeakSet[Engine]" = weakref.WeakSet()


@event.listens_for(Engine, "engine_connect")
def _track_engine(connection):
    _engines.add(connection.engine)


@pytest.fixture(autouse=True)
def _close_database_connections():
    """Dispose of every engine the test used, including apps a test builds itself.

    Without this, each test leaves pooled SQLite connections for the garbage collector, shown as
    "ResourceWarning: unclosed database" when warnings are switched on.
    """
    yield
    for engine in list(_engines):
        engine.dispose()
    _engines.clear()


@pytest.fixture
def app(tmp_path):
    """A fresh app on its own SQLite file, built by the real migrations, with seed data loaded."""
    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'test.sqlite3'}", service_token=TOKEN, testing=True))
    with app.app_context():
        upgrade()
        seed_centres()
    yield app
    with app.app_context():
        db.session.remove()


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
