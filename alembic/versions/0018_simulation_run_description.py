"""add simulation run description"""
import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("simulation_input_runs", sa.Column("description", sa.String(1000), nullable=False, server_default=""))


def downgrade():
    op.drop_column("simulation_input_runs", "description")
