import os

os.environ["PROD_SIM_DATABASE_URL"] = "sqlite://"

from fastapi.testclient import TestClient

from app.main import app


def test_kpi_and_manual_value_flow():
    with TestClient(app) as client:
        created = client.post("/api/v1/kpis", json={
            "name": "Production output", "code": "production_output", "unit": "tonnes",
            "frequency": "daily", "source_type": "manual", "source_config": {},
        })
        assert created.status_code == 201, created.text
        kpi_id = created.json()["id"]
        values = client.post(f"/api/v1/kpis/{kpi_id}/values/manual", json={
            "values": [{"observed_at": "2026-01-01T00:00:00", "value": 120.5}]
        })
        assert values.status_code == 200
        assert values.json()["inserted"] == 1
        listed = client.get(f"/api/v1/kpis/{kpi_id}/values")
        assert listed.json()[0]["value"] == 120.5
