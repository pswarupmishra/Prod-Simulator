"""add project KPI configuration options"""
import uuid

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("kpi_config_options"):
        op.create_table(
            "kpi_config_options",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("unit_id", sa.String(80), nullable=False),
            sa.Column("kind", sa.String(30), nullable=False),
            sa.Column("value", sa.String(100), nullable=False),
            sa.Column("label", sa.String(100), nullable=False),
            sa.UniqueConstraint("unit_id", "kind", "value", name="uq_kpi_config_option"),
        )
        op.create_index("ix_kpi_config_options_unit_id", "kpi_config_options", ["unit_id"])
        op.create_index("ix_kpi_config_options_kind", "kpi_config_options", ["kind"])
    rows = bind.execute(
        sa.text("SELECT DISTINCT unit_id, category, data_type, engineering_unit FROM kpi_definitions")
    ).mappings()
    seen = set()
    options = []
    for row in rows:
        for kind, value in (("category", row["category"]), ("data_type", row["data_type"]), ("unit", row["engineering_unit"])):
            key = (row["unit_id"], kind, value)
            if key in seen:
                continue
            seen.add(key)
            label = value.replace("_", " ").title() if kind == "data_type" else (value or "No unit")
            options.append({"id": str(uuid.uuid4()), "unit_id": row["unit_id"], "kind": kind, "value": value, "label": label})
    existing = set(
        bind.execute(sa.text("SELECT unit_id, kind, value FROM kpi_config_options")).all()
    )
    options = [row for row in options if (row["unit_id"], row["kind"], row["value"]) not in existing]
    if options:
        table = sa.table(
            "kpi_config_options",
            sa.column("id"), sa.column("unit_id"), sa.column("kind"), sa.column("value"), sa.column("label"),
        )
        op.bulk_insert(table, options)


def downgrade():
    op.drop_index("ix_kpi_config_options_kind", table_name="kpi_config_options")
    op.drop_index("ix_kpi_config_options_unit_id", table_name="kpi_config_options")
    op.drop_table("kpi_config_options")
