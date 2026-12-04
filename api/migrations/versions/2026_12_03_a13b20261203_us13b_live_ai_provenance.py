"""US13b add live AI suggestion provenance.

Revision ID: a13b20261203
Revises: c7e169ca1f6d
"""

import sqlalchemy as sa
from alembic import op

revision = "a13b20261203"
down_revision = "c7e169ca1f6d"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("suggestions") as batch:
        batch.drop_constraint(
            "ck_suggestions_provenance",
            type_="check",
        )
        batch.create_check_constraint(
            "ck_suggestions_provenance",
            "provenance IN ('authored_fixture', "
            "'recorded_ai_output', 'live_ai_output')",
        )


def downgrade():
    connection = op.get_bind()
    count = connection.execute(
        sa.text(
            "SELECT COUNT(*) FROM suggestions "
            "WHERE provenance = 'live_ai_output'"
        )
    ).scalar()

    if count:
        raise RuntimeError(
            "Cannot downgrade while live AI suggestions exist."
        )

    with op.batch_alter_table("suggestions") as batch:
        batch.drop_constraint(
            "ck_suggestions_provenance",
            type_="check",
        )
        batch.create_check_constraint(
            "ck_suggestions_provenance",
            "provenance IN ('authored_fixture', 'recorded_ai_output')",
        )
