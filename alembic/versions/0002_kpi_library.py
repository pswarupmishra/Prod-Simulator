"""add KPI library metadata"""
import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    existing_columns = {column["name"] for column in sa.inspect(bind).get_columns("kpi_definitions")}
    added_category = "category" not in existing_columns
    added_data_type = "data_type" not in existing_columns
    if added_category:
        op.add_column("kpi_definitions", sa.Column("category", sa.String(100), nullable=True))
    if added_data_type:
        op.add_column("kpi_definitions", sa.Column("data_type", sa.String(40), nullable=True))
    if "average_value" not in existing_columns:
        op.add_column("kpi_definitions", sa.Column("average_value", sa.Float(), nullable=True))
    op.execute("UPDATE kpi_definitions SET category = 'General' WHERE category IS NULL")
    op.execute("UPDATE kpi_definitions SET data_type = 'number' WHERE data_type IS NULL")
    existing_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("kpi_definitions")}
    with op.batch_alter_table("kpi_definitions") as batch:
        if added_category:
            batch.alter_column("category", nullable=False)
        if added_data_type:
            batch.alter_column("data_type", nullable=False)
        if "ix_kpi_definitions_category" not in existing_indexes:
            batch.create_index("ix_kpi_definitions_category", ["category"])
        if "ix_kpi_definitions_data_type" not in existing_indexes:
            batch.create_index("ix_kpi_definitions_data_type", ["data_type"])


def downgrade():
    with op.batch_alter_table("kpi_definitions") as batch:
        batch.drop_index("ix_kpi_definitions_data_type")
        batch.drop_index("ix_kpi_definitions_category")
        batch.drop_column("average_value")
        batch.drop_column("data_type")
        batch.drop_column("category")
