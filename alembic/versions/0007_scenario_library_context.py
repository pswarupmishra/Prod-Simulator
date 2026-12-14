"""map scenarios to a KPI library context"""
import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("DROP TABLE IF EXISTS _alembic_tmp_scenario_revisions")
        op.add_column(
            "scenario_revisions", sa.Column("library_scope_id", sa.String(36), nullable=True)
        )
        op.create_index(
            "ix_scenario_revisions_library_scope_id",
            "scenario_revisions",
            ["library_scope_id"],
        )
    else:
        with op.batch_alter_table("scenario_revisions") as batch:
            batch.add_column(sa.Column("library_scope_id", sa.String(36), nullable=True))
            batch.create_foreign_key(
                "fk_scenario_revision_library_scope",
                "kpi_library_scopes",
                ["library_scope_id"],
                ["id"],
            )
            batch.create_index("ix_scenario_revisions_library_scope_id", ["library_scope_id"])
    op.execute(
        "UPDATE scenario_revisions SET library_scope_id = "
        "(SELECT id FROM kpi_library_scopes WHERE unit_id = 'HSM-2' "
        "AND site = 'VJNR' AND process = 'Hot Rolling' AND plant = 'HSM-2' LIMIT 1) "
        "WHERE library_scope_id IS NULL"
    )


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.drop_index("ix_scenario_revisions_library_scope_id", table_name="scenario_revisions")
        op.drop_column("scenario_revisions", "library_scope_id")
    else:
        with op.batch_alter_table("scenario_revisions") as batch:
            batch.drop_index("ix_scenario_revisions_library_scope_id")
            batch.drop_constraint("fk_scenario_revision_library_scope", type_="foreignkey")
            batch.drop_column("library_scope_id")
