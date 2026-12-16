"""Keep multiple saved prediction runs per simulation input run."""

from alembic import op
from vizflow.prediction_schema import upgrade_prediction_history

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade():
    upgrade_prediction_history(op.get_bind())


def downgrade():
    raise RuntimeError("Prediction history cannot be downgraded without discarding saved runs.")
