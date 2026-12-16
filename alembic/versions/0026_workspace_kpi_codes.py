"""Permit independent workspace libraries to use the same business KPI code."""

from alembic import op
from vizflow.workspace_schema import upgrade_kpi_codes

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if connection.dialect.name == "sqlite":
        with op.get_context().autocommit_block():
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            try:
                upgrade_kpi_codes(connection)
            finally:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            if connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("KPI workspace migration failed foreign-key verification")
    else:
        upgrade_kpi_codes(connection)


def downgrade():
    raise RuntimeError("Workspace KPI codes cannot be merged safely.")
