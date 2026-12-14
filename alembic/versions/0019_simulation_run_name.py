"""add simulation run name"""
import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("simulation_input_runs", sa.Column("name", sa.String(200), nullable=False, server_default=""))


def downgrade():
    op.drop_column("simulation_input_runs", "name")
