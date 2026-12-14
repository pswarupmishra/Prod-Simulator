"""add simulation description"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "simulation_definitions",
        sa.Column("description", sa.String(1000), nullable=False, server_default=""),
    )


def downgrade():
    op.drop_column("simulation_definitions", "description")
