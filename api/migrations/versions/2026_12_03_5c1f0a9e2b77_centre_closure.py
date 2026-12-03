"""Centre-closure change request: a booking status for closed centres, and centre audit entries.

Revision ID: 5c1f0a9e2b77
Revises: 41807dfdfe56
Create Date: 2026-12-03 20:50:00

- bookings.status gains "needs_reassignment": closing a centre moves its active bookings there,
  so they stop holding a place until staff move or cancel them.
- audit_entries.item_type gains "centre": closing and reopening a centre are audited.
Check constraints are rebuilt by hand (autogenerate does not detect them). Existing rows pass both.
"""

from alembic import op

revision = "5c1f0a9e2b77"
down_revision = "41807dfdfe56"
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
    # Flagged bookings have no meaning before this change: put them back to active first.
    op.execute("UPDATE bookings SET status = 'active' WHERE status = 'needs_reassignment'")
    op.execute("DELETE FROM audit_entries WHERE item_type = 'centre'")
    with op.batch_alter_table("audit_entries") as batch:
        batch.drop_constraint("ck_audit_entries_item_type", type_="check")
        batch.create_check_constraint(
            "ck_audit_entries_item_type", "item_type IN ('booking', 'support_request', 'suggestion')"
        )
    with op.batch_alter_table("bookings") as batch:
        batch.drop_constraint("ck_bookings_status", type_="check")
        batch.create_check_constraint("ck_bookings_status", "status IN ('active', 'cancelled')")
