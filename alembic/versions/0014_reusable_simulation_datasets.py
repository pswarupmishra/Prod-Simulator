"""allow datasets to be reused across simulations"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("simulation_definitions") as batch_op:
        batch_op.drop_constraint("uq_simulation_dataset", type_="unique")


def downgrade():
    with op.batch_alter_table("simulation_definitions") as batch_op:
        batch_op.create_unique_constraint("uq_simulation_dataset", ["historical_dataset_id"])
