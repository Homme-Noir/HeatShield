"""Centre closure change request: needs_reassignment booking status and centre audit entries.
IWEGBU STEPHEN
STUDENT ID: 2528167

Revision ID: 5e2a9c4b7d10
Revises: a13b20261203
Create Date: 2026-12-03 21:00:00

- bookings.status may now be 'needs_reassignment' (set when a booking's centre closes).
- audit_entries.item_type may now be 'centre' (who closed or reopened a centre, and when).

Both are check constraints, which autogenerate does not detect, so this is written by hand.
Upgrading only widens the allowed values, so existing rows pass.

Downgrade: the old constraints do not allow the new values, so rows using them are changed
first. Flagged bookings become 'cancelled' (they hold no place, which matches 'cancelled'), and
centre audit entries are removed. This loses closure history, so only downgrade in development.
"""

from alembic import op

revision = "5e2a9c4b7d10"
down_revision = "a13b20261203"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("bookings") as batch:
        batch.drop_constraint("ck_bookings_status", type_="check")
        batch.create_check_constraint("ck_bookings_status", "status IN ('active', 'cancelled', 'needs_reassignment')")
    with op.batch_alter_table("audit_entries") as batch:
        batch.drop_constraint("ck_audit_entries_item_type", type_="check")
        batch.create_check_constraint(
            "ck_audit_entries_item_type", "item_type IN ('booking', 'support_request', 'suggestion', 'centre')"
        )


def downgrade():
    op.execute("UPDATE bookings SET status = 'cancelled' WHERE status = 'needs_reassignment'")
    op.execute("DELETE FROM audit_entries WHERE item_type = 'centre'")
    with op.batch_alter_table("audit_entries") as batch:
        batch.drop_constraint("ck_audit_entries_item_type", type_="check")
        batch.create_check_constraint(
            "ck_audit_entries_item_type", "item_type IN ('booking', 'support_request', 'suggestion')"
        )
    with op.batch_alter_table("bookings") as batch:
        batch.drop_constraint("ck_bookings_status", type_="check")
        batch.create_check_constraint("ck_bookings_status", "status IN ('active', 'cancelled')")
