"""US10f: database safeguards so simultaneous bookings cannot overbook.
IWEGBU STEPHEN
STUDENT ID: 2528167

Revision ID: 9b3f1d6c2a47
Revises: 5e2a9c4b7d10
Create Date: 2026-12-03 23:30:00

The service checks capacity, closed centres and existing bookings, then saves. Two requests at the
same moment can both pass those checks. SQLite runs triggers and unique indexes while it holds the
write lock, so these rules cannot be raced:

- tr_bookings_guard_insert / tr_bookings_guard_update: refuse an active booking at a closed centre
  ('centre_closed') or a full one ('centre_full'). The service turns these into the usual 409.
- ux_bookings_one_live_per_request: one booking per support request unless it is cancelled
  (requested by Oluwatobi for his double-booking fix). needs_reassignment still counts as live.

Existing data: databases may already hold a request with two live bookings (the bug found on
1 December). The upgrade keeps the oldest live booking, cancels the others and records each one in
the audit trail, so the index can be created instead of the upgrade failing.

Written by hand: autogenerate does not create triggers or data fixes.
IMPORTANT for future migrations: batch_alter_table on "bookings" rebuilds the table and drops these
triggers. Such a migration must run the CREATE TRIGGER statements again.
"""

import sqlalchemy as sa
from alembic import op

revision = "9b3f1d6c2a47"
down_revision = "5e2a9c4b7d10"
branch_labels = None
depends_on = None

_DUPLICATES = (
    "status != 'cancelled' AND id NOT IN "
    "(SELECT min(id) FROM bookings WHERE status != 'cancelled' GROUP BY support_request_id)"
)

_GUARD = """
BEGIN
    SELECT RAISE(ABORT, 'centre_closed')
    WHERE (SELECT is_open FROM centres WHERE id = NEW.centre_id) = 0;
    SELECT RAISE(ABORT, 'centre_full')
    WHERE (SELECT count(*) FROM bookings
           WHERE centre_id = NEW.centre_id AND status = 'active' AND id IS NOT NEW.id)
          >= (SELECT capacity FROM centres WHERE id = NEW.centre_id);
END
"""

CREATE_TRIGGERS = (
    "CREATE TRIGGER tr_bookings_guard_insert BEFORE INSERT ON bookings WHEN NEW.status = 'active'" + _GUARD,
    "CREATE TRIGGER tr_bookings_guard_update BEFORE UPDATE OF status, centre_id ON bookings "
    "WHEN NEW.status = 'active' AND (OLD.status != 'active' OR OLD.centre_id != NEW.centre_id)" + _GUARD,
)


def upgrade():
    op.execute(
        "INSERT INTO audit_entries (actor, item_type, item_id, action, old_value, new_value, created_at) "
        "SELECT 'us10f-migration', 'booking', id, 'cancelled_duplicate', "
        "'{\"centre_id\": ' || centre_id || ', \"status\": \"' || status || '\"}', "
        "'{\"centre_id\": ' || centre_id || ', \"status\": \"cancelled\"}', CURRENT_TIMESTAMP "
        f"FROM bookings WHERE {_DUPLICATES}"
    )
    op.execute(f"UPDATE bookings SET status = 'cancelled' WHERE {_DUPLICATES}")
    op.create_index(
        "ux_bookings_one_live_per_request",
        "bookings",
        ["support_request_id"],
        unique=True,
        sqlite_where=sa.text("status != 'cancelled'"),
    )
    for statement in CREATE_TRIGGERS:
        op.execute(statement)


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS tr_bookings_guard_update")
    op.execute("DROP TRIGGER IF EXISTS tr_bookings_guard_insert")
    op.drop_index("ux_bookings_one_live_per_request", table_name="bookings")
