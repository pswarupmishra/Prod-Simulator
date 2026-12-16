"""Named users, groups and authenticated sessions in the primary database."""
from alembic import op
from vizflow.identity import AccessUser, AccessGroup, AccessMembership, AccessSession

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade():
    for table in (AccessUser.__table__, AccessGroup.__table__, AccessMembership.__table__, AccessSession.__table__):
        table.create(op.get_bind(), checkfirst=True)


def downgrade():
    for table in (AccessSession.__table__, AccessMembership.__table__, AccessGroup.__table__, AccessUser.__table__):
        table.drop(op.get_bind(), checkfirst=True)
