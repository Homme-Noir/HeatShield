"""The SQLAlchemy and migration objects. Models in every slice use `db.Model`."""

import sqlite3
from typing import Any

from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
migrate = Migrate()


@event.listens_for(Engine, "connect")
def _enforce_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Database review (Iwegbu Stephen): make SQLite enforce foreign keys.

    SQLite ignores FOREIGN KEY rules unless each connection switches them on, so without this a
    booking could point at a centre or support request that does not exist. Other databases
    enforce foreign keys already, so they are left alone. Migrations switch the rule off while
    they rebuild tables and back on afterwards (see migrations/env.py).
    """
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
