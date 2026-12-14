"""add named KPI predictor mappings"""
import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if sa.inspect(bind).has_table("kpi_maps"):
        return
    op.create_table(
        "kpi_maps",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("library_scope_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("x_kpi_ids", sa.JSON(), nullable=False),
        sa.Column("y_kpi_ids", sa.JSON(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["library_scope_id"], ["kpi_library_scopes.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("library_scope_id", "name", name="uq_kpi_map_name"),
        sa.UniqueConstraint("library_scope_id", "content_hash", name="uq_kpi_map_content"),
    )
    op.create_index("ix_kpi_maps_library_scope_id", "kpi_maps", ["library_scope_id"])


def downgrade():
    op.drop_index("ix_kpi_maps_library_scope_id", table_name="kpi_maps")
    op.drop_table("kpi_maps")
