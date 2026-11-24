"""Add category and priority to support requests.
IWEGBU STEPHEN
STUDENT ID: 2528167"""

import sqlalchemy as sa
from alembic import op

revision = "us05a_category_priority"
down_revision = "63de91815454"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "support_requests",
        sa.Column("category", sa.String(40), nullable=False, server_default="other"),
    )
    op.add_column(
        "support_requests",
        sa.Column("priority", sa.String(20), nullable=False, server_default="medium"),
    )


def downgrade():
    with op.batch_alter_table("support_requests") as batch:
        batch.drop_column("priority")
        batch.drop_column("category")