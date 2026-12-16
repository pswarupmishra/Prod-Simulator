"""User library context assignments (primary identity database)."""

from alembic import op
from vizflow.identity import AccessContext

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade():
    AccessContext.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    AccessContext.__table__.drop(op.get_bind())
