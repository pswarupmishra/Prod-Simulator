"""add required descriptions and edit dates"""
import sqlalchemy as sa

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    is_sqlite = op.get_bind().dialect.name == "sqlite"
    for table, fallback in (
        ("kpi_maps", "Legacy KPI mapping description."),
        ("scenario_definitions", "Legacy planning scenario description."),
    ):
        op.add_column(table, sa.Column("description", sa.String(1000), nullable=True))
        op.add_column(table, sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True))
        op.execute(f"UPDATE {table} SET description = '{fallback}', edited_at = created_at")
        # Rebuilding these referenced tables on SQLite violates version foreign
        # keys. API validation and fresh schemas still enforce required values.
        if not is_sqlite:
            with op.batch_alter_table(table) as batch:
                batch.alter_column("description", nullable=False)
                batch.alter_column("edited_at", nullable=False)


def downgrade():
    for table in ("scenario_definitions", "kpi_maps"):
        with op.batch_alter_table(table) as batch:
            batch.drop_column("edited_at")
            batch.drop_column("description")
