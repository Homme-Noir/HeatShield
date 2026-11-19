"""The models and the migration files must agree, or teammates get different databases."""

from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect

from heatshield_api import Settings, create_app
from heatshield_api.shared.db import db


def test_migrations_match_models(tmp_path):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'm.sqlite3'}", service_token="t" * 20, testing=True))
    with app.app_context():
        upgrade()
        with db.engine.connect() as conn:
            diff = compare_metadata(MigrationContext.configure(conn), db.metadata)
        assert diff == [], f"Model changes without a migration: {diff}. Run: flask db migrate -m '...'"


def test_downgrade_then_upgrade_works(tmp_path):
    app = create_app(Settings(database_url=f"sqlite:///{tmp_path / 'd.sqlite3'}", service_token="t" * 20, testing=True))
    with app.app_context():
        upgrade()
        downgrade(revision="base")
        assert "centres" not in inspect(db.engine).get_table_names()
        upgrade()
        assert "centres" in inspect(db.engine).get_table_names()
