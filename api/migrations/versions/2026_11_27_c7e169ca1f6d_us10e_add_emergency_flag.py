"""US10e add emergency flag to support requests.
IWEGBU STEPHEN
STUDENT ID: 2528167

Revision ID: c7e169ca1f6d
Revises: 57b66e0b9be5
Create Date: 2026-11-27 14:11:59

Existing requests start unflagged (server defaults), so the migration works on databases that
already hold requests. They are re-checked the next time their description is edited.
"""

import sqlalchemy as sa
from alembic import op

revision = "c7e169ca1f6d"
down_revision = "57b66e0b9be5"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("support_requests") as batch:
        batch.add_column(sa.Column("emergency_flag", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("emergency_terms", sa.Text(), nullable=False, server_default="[]"))
        batch.create_index(batch.f("ix_support_requests_emergency_flag"), ["emergency_flag"], unique=False)


def downgrade():
    with op.batch_alter_table("support_requests") as batch:
        batch.drop_index(batch.f("ix_support_requests_emergency_flag"))
        batch.drop_column("emergency_terms")
        batch.drop_column("emergency_flag")
