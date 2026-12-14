"""add mapping-backed versioned scenario definitions"""
import sqlalchemy as sa

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "scenario_definitions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("scenario_id", sa.String(36), nullable=False),
        sa.Column("library_scope_id", sa.String(36), nullable=False),
        sa.Column("kpi_map_version_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_latest", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["library_scope_id"], ["kpi_library_scopes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["kpi_map_version_id"], ["kpi_maps.id"]),
        sa.UniqueConstraint("scenario_id", "version", name="uq_scenario_definition_version"),
    )
    for column in ("scenario_id", "library_scope_id", "kpi_map_version_id", "is_latest"):
        op.create_index(f"ix_scenario_definitions_{column}", "scenario_definitions", [column])


def downgrade():
    op.drop_table("scenario_definitions")
