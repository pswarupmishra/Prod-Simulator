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
        assert connection.execute("select version_num from alembic_version").fetchone()[0] == "0026"
        connection.execute("update kpi_definitions set name='Preserve this KPI' where kpi_id='slab_mt'")
    subprocess.run(command, env=env, check=True, capture_output=True)
    for path in (primary, demo):
        with sqlite3.connect(path) as connection:
            assert connection.execute("select count(*) from kpi_definitions").fetchone()[0] == 5
            assert "simulation_input_runs" in {row[0] for row in connection.execute("select name from sqlite_master where type='table'")}
            assert "simulation_run_predictions" in {row[0] for row in connection.execute("select name from sqlite_master where type='table'")}
    with sqlite3.connect(primary) as connection:
        assert connection.execute("select name from kpi_definitions where kpi_id='slab_mt'").fetchone()[0] == "Preserve this KPI"


def test_restart_keeps_loaded_public_demos_and_report_files(tmp_path):
    primary, demo = tmp_path/'primary.db', tmp_path/'demo.db'
    reports=tmp_path/'reports'
    env={**os.environ,'DATABASE_URL':f'sqlite:///{primary}',
         'DEMO_DATABASE_URL':f'sqlite:///{demo}','VIZFLOW_REPORTS_DIR':str(reports),
         'VIZFLOW_DATABASE_SETTINGS_FILE':str(tmp_path/'connection.json')}
    command=[sys.executable,'-m','vizflow.cli.bootstrap']
    subprocess.run(command,env=env,check=True,capture_output=True)
    script="""
from vizflow.public_demo import load_public_pack, load_operations_pack
from vizflow.report_storage import saved_report
from vizflow.db import DemoSessionLocal
from vizflow.models import SimulationVariableConfig
from sqlalchemy import select
with DemoSessionLocal() as db:
    config=db.scalar(select(SimulationVariableConfig).where(SimulationVariableConfig.is_latest.is_(True)))
    config.max_x=10
    config.max_y=10
    db.commit()
load_public_pack()
load_operations_pack()
saved_report('demo', 'restart-check', lambda: b'%PDF-1.4\\npersistent test report')
"""
    loaded=subprocess.run([sys.executable,'-c',script],env=env,capture_output=True,text=True)
    assert loaded.returncode==0, loaded.stderr
    before={p.relative_to(reports):p.read_bytes() for p in reports.rglob('*.pdf')}
    assert before
    subprocess.run(command,env=env,check=True,capture_output=True)
    with sqlite3.connect(demo) as connection:
        assert connection.execute('select count(*) from simulation_definitions').fetchone()[0]==45
        assert connection.execute('select count(*) from simulation_input_runs').fetchone()[0]==180
        assert connection.execute('select count(*) from historical_datasets').fetchone()[0]==27
        assert connection.execute('pragma integrity_check').fetchone()[0]=='ok'
    assert {p.relative_to(reports):p.read_bytes() for p in reports.rglob('*.pdf')}==before
