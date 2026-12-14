"""add site process plant KPI library scopes"""
import uuid

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("kpi_library_scopes"):
        op.create_table(
            "kpi_library_scopes",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("unit_id", sa.String(80), nullable=False),
            sa.Column("site", sa.String(100), nullable=False),
            sa.Column("process", sa.String(100), nullable=False),
            sa.Column("plant", sa.String(100), nullable=False),
            sa.UniqueConstraint("unit_id", "site", "process", "plant", name="uq_kpi_library_scope"),
        )
        for column in ("unit_id", "site", "process", "plant"):
            op.create_index(f"ix_kpi_library_scopes_{column}", "kpi_library_scopes", [column])
    columns = {column["name"] for column in sa.inspect(bind).get_columns("kpi_definitions")}
    if "library_scope_id" not in columns:
        with op.batch_alter_table("kpi_definitions") as batch:
            batch.add_column(sa.Column("library_scope_id", sa.String(36), nullable=True))
            batch.create_index("ix_kpi_definitions_library_scope_id", ["library_scope_id"])
            batch.create_foreign_key(
                "fk_kpi_definition_library_scope", "kpi_library_scopes", ["library_scope_id"], ["id"]
            )

    units = [row[0] for row in bind.execute(sa.text("SELECT DISTINCT unit_id FROM kpi_definitions"))]
    for unit_id in units:
        site, process, plant = "VJNR", "Hot Rolling", unit_id
        for kind, value in (("site", site), ("process", process), ("plant", plant)):
            exists = bind.execute(
                sa.text("SELECT 1 FROM kpi_config_options WHERE unit_id=:u AND kind=:k AND value=:v"),
                {"u": unit_id, "k": kind, "v": value},
            ).first()
            if not exists:
                bind.execute(
                    sa.text("INSERT INTO kpi_config_options (id,unit_id,kind,value,label) VALUES (:id,:u,:k,:v,:v)"),
                    {"id": str(uuid.uuid4()), "u": unit_id, "k": kind, "v": value},
                )
        scope_id = bind.execute(
            sa.text("SELECT id FROM kpi_library_scopes WHERE unit_id=:u AND site=:s AND process=:p AND plant=:l"),
            {"u": unit_id, "s": site, "p": process, "l": plant},
        ).scalar()
        if not scope_id:
            scope_id = str(uuid.uuid4())
            bind.execute(
                sa.text("INSERT INTO kpi_library_scopes (id,unit_id,site,process,plant) VALUES (:id,:u,:s,:p,:l)"),
                {"id": scope_id, "u": unit_id, "s": site, "p": process, "l": plant},
            )
        bind.execute(
            sa.text("UPDATE kpi_definitions SET library_scope_id=:scope WHERE unit_id=:u AND library_scope_id IS NULL"),
            {"scope": scope_id, "u": unit_id},
        )


def downgrade():
    with op.batch_alter_table("kpi_definitions") as batch:
        batch.drop_constraint("fk_kpi_definition_library_scope", type_="foreignkey")
        batch.drop_index("ix_kpi_definitions_library_scope_id")
        batch.drop_column("library_scope_id")
    op.drop_table("kpi_library_scopes")
