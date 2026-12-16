"""Workspace-scoped libraries and named-user workspace assignments."""

import sqlalchemy as sa

from alembic import op
from vizflow.identity import AccessWorkspace
from vizflow.workspace_schema import upgrade_scopes

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if connection.dialect.name == "sqlite":
        with op.get_context().autocommit_block():
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            try:
                upgrade_scopes(connection)
            finally:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            if connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("Workspace migration failed foreign-key verification")
    else:
        upgrade_scopes(connection)
    AccessWorkspace.__table__.create(connection, checkfirst=True)
    connection.execute(
        sa.text(
            "INSERT INTO access_workspaces (user_id, workspace) SELECT DISTINCT c.user_id, 'Production' FROM access_contexts c WHERE NOT EXISTS (SELECT 1 FROM access_workspaces w WHERE w.user_id=c.user_id AND w.workspace='Production')"
        )
    )


def downgrade():
    raise RuntimeError(
        "Workspace removal would merge independent libraries; downgrade is not supported."
    )
