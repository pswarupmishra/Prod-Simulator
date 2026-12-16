import sqlalchemy as sa

from vizflow.prediction_schema import upgrade_prediction_history


def test_existing_prediction_is_preserved_and_run_can_have_multiple_results(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE simulation_input_runs (id VARCHAR(36) PRIMARY KEY)"
        )
        connection.exec_driver_sql("INSERT INTO simulation_input_runs VALUES ('run1')")
        connection.exec_driver_sql(
            'CREATE TABLE simulation_run_predictions (id VARCHAR(36) PRIMARY KEY, input_run_id VARCHAR(36) NOT NULL UNIQUE REFERENCES simulation_input_runs(id), "values" JSON NOT NULL, manifest JSON NOT NULL, created_by VARCHAR(100) NOT NULL, created_at DATETIME NOT NULL)'
        )
        connection.exec_driver_sql(
            "INSERT INTO simulation_run_predictions VALUES (?, ?, ?, ?, ?, ?)",
            ("old1", "run1", '[{"date":"2026-01-01"}]', "{}", "admin", "2026-01-01"),
        )
        upgrade_prediction_history(connection)
        upgrade_prediction_history(connection)
        old = (
            connection.execute(sa.text("SELECT * FROM simulation_run_predictions")).mappings().one()
        )
        assert old["id"] == "old1" and old["prediction_code"] == "PRED-OLD1"
        assert old["values"] == '[{"date":"2026-01-01"}]'
        connection.exec_driver_sql(
            'INSERT INTO simulation_run_predictions (id,input_run_id,"values",manifest,created_by,created_at,prediction_code,request_key) VALUES (?,?,?,?,?,?,?,?)',
            ("new2", "run1", "[]", "{}", "admin", "2026-01-02", "PRED-NEW2", "key2"),
        )
        assert (
            connection.execute(sa.text("SELECT COUNT(*) FROM simulation_run_predictions")).scalar()
            == 2
        )
    engine.dispose()
