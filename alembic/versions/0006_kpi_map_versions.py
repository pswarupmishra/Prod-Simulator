"""add immutable KPI map versions"""
import sqlalchemy as sa

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("kpi_maps") as batch:
        batch.add_column(sa.Column("map_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("is_latest", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
        batch.drop_constraint("uq_kpi_map_name", type_="unique")
        batch.drop_constraint("uq_kpi_map_content", type_="unique")
    op.execute("UPDATE kpi_maps SET map_id = id WHERE map_id IS NULL")
    with op.batch_alter_table("kpi_maps") as batch:
        batch.alter_column("map_id", nullable=False)
        batch.create_unique_constraint("uq_kpi_map_version", ["map_id", "version"])
        batch.create_index("ix_kpi_maps_map_id", ["map_id"])
        batch.create_index("ix_kpi_maps_is_latest", ["is_latest"])


def downgrade():
    with op.batch_alter_table("kpi_maps") as batch:
        batch.drop_index("ix_kpi_maps_is_latest")
        batch.drop_index("ix_kpi_maps_map_id")
        batch.drop_constraint("uq_kpi_map_version", type_="unique")
        batch.drop_column("deleted_at")
        batch.drop_column("is_latest")
        batch.drop_column("version")
        batch.drop_column("map_id")
        batch.create_unique_constraint("uq_kpi_map_name", ["library_scope_id", "name"])
        batch.create_unique_constraint("uq_kpi_map_content", ["library_scope_id", "content_hash"])
