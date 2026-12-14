"""add historical dataset description"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "historical_datasets",
        sa.Column(
            "description",
            sa.String(1000),
            nullable=False,
            server_default="Historical dataset created for scenario analysis.",
        ),
    )


def downgrade():
    op.drop_column("historical_datasets", "description")
