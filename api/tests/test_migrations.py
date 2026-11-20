"""The models and the migration files must agree, or teammates get different databases."""

import re
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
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


MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
NAME_PATTERN = re.compile(r"^\d{4}_\d{2}_\d{2}_[0-9a-f]{12}_[a-z0-9_]+\.py$")


def scripts():
    config = Config(str(MIGRATIONS / "alembic.ini"))
    config.set_main_option("script_location", str(MIGRATIONS))
    return ScriptDirectory.from_config(config)


def test_migration_files_are_named_date_revision_message():
    files = [p.name for p in (MIGRATIONS / "versions").glob("*.py")]
    assert files
    bad = [name for name in files if not NAME_PATTERN.match(name)]
    assert not bad, f"Rename to YYYY_MM_DD_<revision>_<message>.py: {bad}"


def test_file_name_matches_the_revision_inside_it():
    for script in scripts().walk_revisions():
        assert f"_{script.revision}_" in Path(script.path).name


def test_one_migration_head():
    heads = scripts().get_heads()
    assert len(heads) == 1, f"Two people added migrations in parallel ({heads}). Run: flask db merge heads"
