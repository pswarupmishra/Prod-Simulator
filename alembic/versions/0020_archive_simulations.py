"""retain simulations with an archive flag"""
import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("simulation_definitions", sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("simulation_definitions", "is_archived")
