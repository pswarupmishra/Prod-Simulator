"""Persist TimesFM predictions for saved simulation input runs."""

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "simulation_run_predictions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "input_run_id",
            sa.String(36),
            sa.ForeignKey("simulation_input_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("values", sa.JSON(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("simulation_run_predictions")
