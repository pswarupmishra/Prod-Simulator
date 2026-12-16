"""Initialize container databases without replacing existing workspace data."""

import subprocess
import sys

from sqlalchemy import inspect

from ..cli.seed import seed
from ..db import Base, DemoSessionLocal, demo_engine, engine, ensure_demo_schema_compatibility
from ..demo import seed_demo_data
from ..identity import initialize_identity


def main():
    existing_tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    if not existing_tables:
        # Migration 0001 used live model metadata. New installations create the
        # current schema directly; existing installations retain their migration path.
        Base.metadata.create_all(engine)
        subprocess.run([sys.executable, "-m", "alembic", "stamp", "head"], check=True)
    else:
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    seed(days=365)
    initialize_identity()
    fresh_demo = "kpi_definitions" not in inspect(demo_engine).get_table_names()
    Base.metadata.create_all(demo_engine)
    ensure_demo_schema_compatibility()
    if fresh_demo:
        with DemoSessionLocal() as db:
            seed_demo_data(db)


if __name__ == "__main__":
    main()
