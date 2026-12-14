"""store simulation run predictor inputs"""
import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("simulation_input_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("run_code", sa.String(60), nullable=False, unique=True),
        sa.Column("simulation_id", sa.String(36), sa.ForeignKey("simulation_definitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("historical_dataset_id", sa.String(36), sa.ForeignKey("historical_datasets.id"), nullable=False),
        sa.Column("interval", sa.String(20), nullable=False),
        sa.Column("number_of_periods", sa.Integer(), nullable=False),
        sa.Column("values", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_simulation_input_runs_run_code", "simulation_input_runs", ["run_code"])
    op.create_index("ix_simulation_input_runs_simulation_id", "simulation_input_runs", ["simulation_id"])


def downgrade():
    op.drop_table("simulation_input_runs")
