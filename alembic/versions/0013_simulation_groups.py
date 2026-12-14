"""add simulation groups and definitions"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "simulation_groups",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("library_scope_id", sa.String(36), sa.ForeignKey("kpi_library_scopes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False, server_default=""),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("library_scope_id", "name", name="uq_simulation_group_scope_name"),
    )
    op.create_index("ix_simulation_groups_library_scope_id", "simulation_groups", ["library_scope_id"])
    op.create_table(
        "simulation_definitions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("simulation_group_id", sa.String(36), sa.ForeignKey("simulation_groups.id", ondelete="CASCADE"), nullable=False),
        sa.Column("historical_dataset_id", sa.String(36), sa.ForeignKey("historical_datasets.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("simulation_group_id", "name", name="uq_simulation_group_name"),
        sa.UniqueConstraint("historical_dataset_id", name="uq_simulation_dataset"),
    )
    op.create_index("ix_simulation_definitions_simulation_group_id", "simulation_definitions", ["simulation_group_id"])
    op.create_index("ix_simulation_definitions_historical_dataset_id", "simulation_definitions", ["historical_dataset_id"])


def downgrade():
    op.drop_table("simulation_definitions")
    op.drop_table("simulation_groups")
