"""add editable simulation configuration"""
import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("simulation_definitions", sa.Column("configuration", sa.JSON(), nullable=False, server_default="{}"))


def downgrade():
    op.drop_column("simulation_definitions", "configuration")
