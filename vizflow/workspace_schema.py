"""Add workspaces without replacing library IDs or their dependent records."""

from uuid import uuid4

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def upgrade_scopes(connection):
    inspector = sa.inspect(connection)
    if "kpi_library_scopes" not in inspector.get_table_names():
        return
    if "workspace" not in {c["name"] for c in inspector.get_columns("kpi_library_scopes")}:
        operations = Operations(MigrationContext.configure(connection))
        with operations.batch_alter_table("kpi_library_scopes") as batch:
            batch.add_column(
                sa.Column("workspace", sa.String(100), nullable=False, server_default="Production")
            )
            batch.drop_constraint("uq_kpi_library_scope", type_="unique")
            batch.create_unique_constraint(
                "uq_kpi_library_scope", ["unit_id", "workspace", "site", "process", "plant"]
            )
            batch.create_index("ix_kpi_library_scopes_workspace", ["workspace"])
    seed_workspace_options(connection)


def seed_workspace_options(connection):
    from .models import KPIConfigOption, KPILibraryScope

    units = set(connection.scalars(sa.select(KPIConfigOption.unit_id))) | set(
        connection.scalars(sa.select(KPILibraryScope.unit_id))
    )
    for unit in units or {"HSM-2"}:
        existing = set(
            connection.scalars(
                sa.select(KPIConfigOption.value).where(
                    KPIConfigOption.unit_id == unit, KPIConfigOption.kind == "workspace"
                )
            )
        )
        for value in ("Production", "Quality", "Planning", "Maintenance"):
            if value not in existing:
                connection.execute(
                    KPIConfigOption.__table__.insert().values(
                        id=str(uuid4()), unit_id=unit, kind="workspace", value=value, label=value
                    )
                )


def upgrade_kpi_codes(connection):
    inspector = sa.inspect(connection)
    constraints = inspector.get_unique_constraints("kpi_definitions")
    old = next((c for c in constraints if c["name"] == "uq_kpi_set"), None)
    if old and "library_scope_id" not in old["column_names"]:
        operations = Operations(MigrationContext.configure(connection))
        with operations.batch_alter_table("kpi_definitions") as batch:
            batch.drop_constraint("uq_kpi_set", type_="unique")
            batch.create_unique_constraint(
                "uq_kpi_set", ["unit_id", "set_version", "library_scope_id", "kpi_id"]
            )
