"""add versioned simulation variable configuration"""

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "simulation_variable_configs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("unit_id", sa.String(80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("is_latest", sa.Boolean(), nullable=False),
        sa.Column("max_x", sa.Integer(), nullable=False),
        sa.Column("max_y", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "unit_id", "version", name="uq_simulation_variable_config_version"
        ),
    )
    op.create_index(
        "ix_simulation_variable_configs_unit_id",
        "simulation_variable_configs",
        ["unit_id"],
    )
    op.create_index(
        "ix_simulation_variable_configs_is_latest",
        "simulation_variable_configs",
        ["is_latest"],
    )
    now = datetime.now(timezone.utc)
    op.bulk_insert(
        sa.table(
            "simulation_variable_configs",
            sa.column("id", sa.String),
            sa.column("unit_id", sa.String),
            sa.column("version", sa.Integer),
            sa.column("is_latest", sa.Boolean),
            sa.column("max_x", sa.Integer),
            sa.column("max_y", sa.Integer),
            sa.column("created_by", sa.String),
            sa.column("created_at", sa.DateTime(timezone=True)),
            sa.column("edited_at", sa.DateTime(timezone=True)),
        ),
        [{
            "id": str(uuid.uuid4()),
            "unit_id": "HSM-2",
            "version": 1,
            "is_latest": True,
            "max_x": 10,
            "max_y": 10,
            "created_by": "migration",
            "created_at": now,
            "edited_at": now,
        }],
    )


def downgrade():
    op.drop_index(
        "ix_simulation_variable_configs_is_latest",
        table_name="simulation_variable_configs",
    )
    op.drop_index(
        "ix_simulation_variable_configs_unit_id",
        table_name="simulation_variable_configs",
    )
    op.drop_table("simulation_variable_configs")
