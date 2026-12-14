"""add scenario-linked historical datasets"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "historical_datasets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("dataset_code", sa.String(40), nullable=False),
        sa.Column("scenario_definition_id", sa.String(36), sa.ForeignKey("scenario_definitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("interval", sa.String(20), nullable=False),
        sa.Column("values", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("dataset_code", name="uq_historical_dataset_code"),
    )
    op.create_index("ix_historical_datasets_dataset_code", "historical_datasets", ["dataset_code"])
    op.create_index("ix_historical_datasets_scenario_definition_id", "historical_datasets", ["scenario_definition_id"])


def downgrade():
    op.drop_index("ix_historical_datasets_scenario_definition_id", table_name="historical_datasets")
    op.drop_index("ix_historical_datasets_dataset_code", table_name="historical_datasets")
    op.drop_table("historical_datasets")
