"""Exercise the first-start path used by Docker, with isolated databases."""
import os
import sqlite3
import subprocess
import sys


def test_bootstrap_initializes_both_databases_and_preserves_existing_data(tmp_path):
    primary, demo = tmp_path / "primary.db", tmp_path / "demo.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{primary}",
           "DEMO_DATABASE_URL": f"sqlite:///{demo}"}
    command = [sys.executable, "-m", "vizflow.cli.bootstrap"]
    subprocess.run(command, env=env, check=True, capture_output=True)
    with sqlite3.connect(primary) as connection:
        assert connection.execute("select version_num from alembic_version").fetchone()[0] == "0023"
        connection.execute("update kpi_definitions set name='Preserve this KPI' where kpi_id='slab_mt'")
    subprocess.run(command, env=env, check=True, capture_output=True)
    for path in (primary, demo):
        with sqlite3.connect(path) as connection:
            assert connection.execute("select count(*) from kpi_definitions").fetchone()[0] == 5
            assert "simulation_input_runs" in {row[0] for row in connection.execute("select name from sqlite_master where type='table'")}
            assert "simulation_run_predictions" in {row[0] for row in connection.execute("select name from sqlite_master where type='table'")}
    with sqlite3.connect(primary) as connection:
        assert connection.execute("select name from kpi_definitions where kpi_id='slab_mt'").fetchone()[0] == "Preserve this KPI"
