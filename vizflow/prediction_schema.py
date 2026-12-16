"""Non-destructive prediction-history upgrade shared by Alembic and demo SQLite."""

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def upgrade_prediction_history(connection):
    inspector = sa.inspect(connection)
    if "simulation_run_predictions" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("simulation_run_predictions")}
    if "prediction_code" in columns:
        return
    operations = Operations(MigrationContext.configure(connection))
    operations.add_column(
        "simulation_run_predictions", sa.Column("prediction_code", sa.String(60), nullable=True)
    )
    operations.add_column(
        "simulation_run_predictions", sa.Column("request_key", sa.String(100), nullable=True)
    )
    table = sa.table("simulation_run_predictions", sa.column("id"), sa.column("prediction_code"))
    for row in connection.execute(sa.select(table.c.id)).all():
        connection.execute(
            table.update()
            .where(table.c.id == row.id)
            .values(prediction_code="PRED-" + row.id.replace("-", "").upper())
        )
    naming = {"uq": "uq_%(table_name)s_%(column_0_name)s"}
    with operations.batch_alter_table(
        "simulation_run_predictions", naming_convention=naming
    ) as batch:
        for constraint in inspector.get_unique_constraints("simulation_run_predictions"):
            if constraint["column_names"] == ["input_run_id"]:
                batch.drop_constraint(
                    constraint["name"] or "uq_simulation_run_predictions_input_run_id",
                    type_="unique",
                )
        batch.alter_column("prediction_code", existing_type=sa.String(60), nullable=False)
        batch.create_unique_constraint("uq_prediction_code", ["prediction_code"])
        batch.create_unique_constraint("uq_prediction_request", ["input_run_id", "request_key"])
        batch.create_index("ix_simulation_run_predictions_input_run_id", ["input_run_id"])
