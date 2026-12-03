"""US12c add created_at to support requests, and database review constraints.
IWEGBU STEPHEN
STUDENT ID: 2528167

Revision ID: 41807dfdfe56
Revises: c7e169ca1f6d
Create Date: 2026-12-02 21:53:51

- created_at (US12c): nullable, because requests saved before this change have no recorded
  creation time. The API reports those as "Creation time not recorded" instead of guessing.
- Category and priority check constraints (database review): autogenerate does not detect check
  constraints, so they are written by hand. Values match schemas.CATEGORIES and PRIORITIES, which
  the API already enforces, so existing rows pass.
"""

import sqlalchemy as sa
from alembic import op

revision = "41807dfdfe56"
down_revision = "c7e169ca1f6d"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("support_requests") as batch:
        batch.add_column(sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_index(batch.f("ix_support_requests_created_at"), ["created_at"], unique=False)
        batch.create_check_constraint(
            "ck_support_requests_category", "category IN ('welfare_check', 'cooling_support', 'other')"
        )
        batch.create_check_constraint("ck_support_requests_priority", "priority IN ('low', 'medium', 'high')")


def downgrade():
    with op.batch_alter_table("support_requests") as batch:
        batch.drop_constraint("ck_support_requests_priority", type_="check")
        batch.drop_constraint("ck_support_requests_category", type_="check")
        batch.drop_index(batch.f("ix_support_requests_created_at"))
        batch.drop_column("created_at")
