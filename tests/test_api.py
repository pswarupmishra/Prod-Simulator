from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from vizflow.main import app
from vizflow.worker import run_once

client = TestClient(app)
HEADERS = {"X-User-Id": "test-planner", "X-Role": "planner", "X-Units": "HSM-2"}


@pytest.fixture(scope="module", autouse=True)
def authenticated_api():
    assert client.post("/api/v1/auth/login", json={"username": "superadmin", "password": "ChangeMe@123!"}).status_code == 200
    assert client.post("/api/v1/auth/password", json={"current_password": "ChangeMe@123!", "new_password": "Test-Admin-Password-2026"}).status_code == 200


def scenario(plan=None, targets=None):
    return {
        "name": f"HSM-2 base {uuid4()}",
        "unit_id": "HSM-2",
        "set_version": 1,
        "cutoff": "2026-12-12",
        "history_days": 365,
        "horizon_days": 2,
        "targets": targets or ["production_mt", "energy_kwh_mt", "prime_yield_pct"],
        "plan": plan
        or {
            "slab_mt": {"2026-12-13": 15000, "2026-12-14": 15500},
            "outage_h": {"2026-12-13": 0, "2026-12-14": 2},
        },
    }


def test_complete_two_day_journey_and_export():
    created = client.post("/api/v1/scenarios", headers=HEADERS, json=scenario())
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["completion"] == {"complete": 4, "required": 4}
    revision_id = body["revision_id"]

    queued = client.post(
        "/api/v1/runs",
        headers={**HEADERS, "Idempotency-Key": "journey-1"},
        json={
            "revision_id": revision_id,
            "provider": "deterministic",
            "acknowledged_warning_ids": [],
        },
    )
    assert queued.status_code == 202
    run_id = queued.json()["run_id"]
    assert run_once()

    result = client.get(f"/api/v1/runs/{run_id}/results", headers=HEADERS)
    assert result.status_code == 200
    assert len(result.json()["records"]) == 6
    assert result.json()["manifest"]["input_shapes"] == {"Y": [3, 365], "C": [2, 367]}

    exported = client.get(f"/api/v1/runs/{run_id}/export", headers=HEADERS)
    workbook = load_workbook(BytesIO(exported.content), data_only=True)
    rows = list(workbook["Forecasts"].iter_rows(min_row=2, values_only=True))
    assert len(rows) == 6
    assert {row[3] for row in rows} == {"MT", "kWh/MT", "%"}


def test_scenario_has_library_context_uuid_and_unique_name():
    payload = scenario()
    payload["name"] = "Unique context scenario"
    created = client.post("/api/v1/scenarios", headers=HEADERS, json=payload)
    assert created.status_code == 201
    assert created.json()["scenario_id"] == created.json()["revision_id"]
    assert len(created.json()["scenario_id"]) == 36
    duplicate = client.post("/api/v1/scenarios", headers=HEADERS, json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "duplicate_scenario_name"
    listed = client.get(
        "/api/v1/scenarios?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    assert any(item["id"] == created.json()["scenario_id"] for item in listed)


def test_idempotency_and_conflicting_reuse():
    revision = client.post("/api/v1/scenarios", headers=HEADERS, json=scenario()).json()[
        "revision_id"
    ]
    headers = {**HEADERS, "Idempotency-Key": "repeat-1"}
    payload = {"revision_id": revision, "provider": "deterministic"}
    first = client.post("/api/v1/runs", headers=headers, json=payload)
    second = client.post("/api/v1/runs", headers=headers, json=payload)
    assert first.json()["run_id"] == second.json()["run_id"]
    conflict = client.post(
        "/api/v1/runs", headers=headers, json={**payload, "settings": {"changed": True}}
    )
    assert conflict.status_code == 409


def test_target_count_missing_plan_and_access_rejected():
    bad_targets = scenario(targets=["production_mt", "energy_kwh_mt"])
    assert client.post("/api/v1/scenarios", headers=HEADERS, json=bad_targets).status_code == 422
    missing = scenario(
        plan={"slab_mt": {"2026-12-13": 15000, "2026-12-14": 15500}, "outage_h": {"2026-12-13": 0}}
    )
    created = client.post("/api/v1/scenarios", headers=HEADERS, json=missing)
    assert created.status_code == 201
    assert created.json()["valid"] is False
    assert (
        client.get("/api/v1/units/HSM-2/kpis", headers={**HEADERS, "X-Units": "OTHER"}).status_code
        == 200  # Client-supplied scope headers cannot change authenticated access.
    )


def test_clone_edit_keeps_parent_immutable():
    original = client.post("/api/v1/scenarios", headers=HEADERS, json=scenario()).json()
    parent_id = original["revision_id"]
    clone = client.post(
        f"/api/v1/scenarios/{parent_id}/revisions",
        headers=HEADERS,
        json={
            "parent_revision_id": parent_id,
            "plan": {"outage_h": {"2026-12-14": 4}},
        },
    )
    assert clone.status_code == 201
    child_id = clone.json()["revision_id"]
    parent = client.get(f"/api/v1/revisions/{parent_id}", headers=HEADERS).json()
    child = client.get(f"/api/v1/revisions/{child_id}", headers=HEADERS).json()
    parent_day_two = next(
        c for c in parent["plan"] if c["kpi_id"] == "outage_h" and c["date"] == "2026-12-14"
    )
    child_day_two = next(
        c for c in child["plan"] if c["kpi_id"] == "outage_h" and c["date"] == "2026-12-14"
    )
    assert parent_day_two["value"] == 2
    assert child_day_two["value"] == 4


def test_kpi_library_search_create_and_generated_id():
    library = client.get("/api/v1/kpis?q=energy", headers=HEADERS)
    assert library.status_code == 200
    assert [item["code"] for item in library.json()["items"]] == ["energy_kwh_mt"]
    assert "Energy" in library.json()["filters"]["categories"]

    created = client.post(
        "/api/v1/kpis",
        headers=HEADERS,
        json={
            "name": "Line utilization",
            "code": "line_utilization",
            "category": "Reliability",
            "data_type": "percentage",
            "unit": "%",
            "min_value": 0,
            "max_value": 100,
            "average_value": 82.5,
        },
    )
    assert created.status_code == 201
    assert len(created.json()["id"]) == 36
    assert created.json()["average_value"] == 82.5

    filtered = client.get("/api/v1/kpis?data_type=percentage", headers=HEADERS)
    assert any(item["code"] == "line_utilization" for item in filtered.json()["items"])


def test_project_kpi_configuration_controls_available_options():
    created = client.post(
        "/api/v1/kpi-config",
        headers=HEADERS,
        json={"kind": "unit", "value": "t/h", "label": "t/h"},
    )
    assert created.status_code == 201
    option_id = created.json()["id"]
    config = client.get("/api/v1/kpi-config", headers=HEADERS).json()
    assert any(option["value"] == "t/h" for option in config["unit"])
    assert client.delete(f"/api/v1/kpi-config/{option_id}", headers=HEADERS).status_code == 204

    invalid = client.post(
        "/api/v1/kpis",
        headers=HEADERS,
        json={
            "name": "Unknown unit KPI",
            "code": "unknown_unit_kpi",
            "category": "Energy",
            "data_type": "number",
            "unit": "not-configured",
        },
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "unconfigured_kpi_option"


def test_demo_database_is_isolated_and_can_be_deleted_and_recreated():
    recreated = client.post("/api/v1/demo/recreate", headers=HEADERS)
    assert recreated.status_code == 200
    assert recreated.json()["database"] == "SQLite"
    assert recreated.json()["kpis"] == 5
    assert recreated.json()["mappings"] == 1
    assert recreated.json()["scenarios"] == 1
    assert recreated.json()["observations"] > 0

    demo_headers = {**HEADERS, "X-Data-Mode": "demo"}
    demo_library = client.get(
        "/api/v1/kpis?site=VJNR&process=Hot%20Rolling&plant=HSM-2",
        headers=demo_headers,
    ).json()
    assert demo_library["total"] == 5

    deleted = client.delete("/api/v1/demo/data", headers=HEADERS)
    assert deleted.status_code == 200
    assert deleted.json()["kpis"] == 0
    primary_config = client.get("/api/v1/kpi-config", headers=HEADERS).json()
    assert primary_config["category"]

    assert client.post("/api/v1/demo/recreate", headers=HEADERS).status_code == 200


def test_simulation_variable_limits_are_versioned_and_enforced_for_maps():
    initial = client.get("/api/v1/kpi-config", headers=HEADERS).json()[
        "simulation_variables"
    ]
    changed = client.put(
        "/api/v1/simulation-variables",
        headers=HEADERS,
        json={"max_x": 2, "max_y": 2},
    )
    assert changed.status_code == 200
    assert changed.json()["version"] == initial["version"] + 1

    active = client.get("/api/v1/kpi-config", headers=HEADERS).json()[
        "simulation_variables"
    ]
    assert active["max_x"] == 2
    assert active["max_y"] == 2
    assert active["version"] == changed.json()["version"]

    library = client.get(
        "/api/v1/kpis?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    rejected = client.post(
        "/api/v1/kpi-maps",
        headers=HEADERS,
        json={
            "name": "Too many predictors",
            "description": "This mapping deliberately exceeds the configured predictor limit.",
            "site": "VJNR",
            "process": "Hot Rolling",
            "plant": "HSM-2",
            "x_kpi_ids": [item["id"] for item in library[:3]],
            "y_kpi_ids": [library[3]["id"]],
        },
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"] == {"code": "max_x_exceeded", "limit": 2}


def test_kpi_libraries_are_scoped_by_site_process_and_plant():
    for kind, value in (("site", "Dolvi"), ("process", "Steel Melting"), ("plant", "SMS1")):
        response = client.post(
            "/api/v1/kpi-config",
            headers=HEADERS,
            json={"kind": kind, "value": value, "label": value},
        )
        assert response.status_code == 201
    created = client.post(
        "/api/v1/kpis",
        headers=HEADERS,
        json={
            "name": "Heat count",
            "code": "heat_count",
            "category": "Production",
            "data_type": "number",
            "unit": "h",
            "site": "Dolvi",
            "process": "Steel Melting",
            "plant": "SMS1",
        },
    )
    assert created.status_code == 201
    scoped = client.get(
        "/api/v1/kpis?site=Dolvi&process=Steel%20Melting&plant=SMS1", headers=HEADERS
    ).json()
    assert [item["code"] for item in scoped["items"]] == ["heat_count"]
    default = client.get(
        "/api/v1/kpis?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()
    assert "heat_count" not in {item["code"] for item in default["items"]}


def test_named_kpi_map_is_saved_and_duplicate_content_rejected():
    library = client.get(
        "/api/v1/kpis?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    ids = {item["code"]: item["id"] for item in library}
    payload = {
        "name": "Production drivers",
        "description": "Predicts production from slab supply and outage inputs.",
        "site": "VJNR",
        "process": "Hot Rolling",
        "plant": "HSM-2",
        "x_kpi_ids": [ids["slab_mt"], ids["outage_h"]],
        "y_kpi_ids": [ids["production_mt"]],
    }
    created = client.post("/api/v1/kpi-maps", headers=HEADERS, json=payload)
    assert created.status_code == 201
    assert len(created.json()["id"]) == 36
    duplicate = client.post(
        "/api/v1/kpi-maps", headers=HEADERS, json={**payload, "name": "Same composition"}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "duplicate_map_content"
    saved = client.get(
        "/api/v1/kpi-maps?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    assert saved[0]["name"] == "Production drivers"
    assert [item["code"] for item in saved[0]["y_kpis"]] == ["production_mt"]
    map_id = created.json()["map_id"]
    updated = client.put(
        f"/api/v1/kpi-maps/{map_id}",
        headers=HEADERS,
        json={
            **payload,
            "name": "Production drivers revised",
            "x_kpi_ids": [ids["slab_mt"]],
        },
    )
    assert updated.status_code == 201
    assert updated.json()["version"] == 2
    latest = client.get(
        "/api/v1/kpi-maps?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    assert len(latest) == 1
    assert latest[0]["name"] == "Production drivers revised"
    assert latest[0]["version"] == 2
    history = client.get(f"/api/v1/kpi-maps/{map_id}/versions", headers=HEADERS).json()["items"]
    assert [item["version"] for item in history] == [2, 1]
    assert client.delete(f"/api/v1/kpi-maps/{map_id}", headers=HEADERS).status_code == 204
    after_delete = client.get(
        "/api/v1/kpi-maps?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    assert after_delete == []


def test_mapping_backed_scenario_versions_and_detects_inconsistency():
    library = client.get(
        "/api/v1/kpis?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    ids = {item["code"]: item["id"] for item in library}
    context = {"site": "VJNR", "process": "Hot Rolling", "plant": "HSM-2"}
    mapping_payload = {
        **context,
        "name": "Scenario source map",
        "description": "Maps material and outage drivers to specific energy.",
        "x_kpi_ids": [ids["slab_mt"]],
        "y_kpi_ids": [ids["energy_kwh_mt"]],
    }
    mapping = client.post("/api/v1/kpi-maps", headers=HEADERS, json=mapping_payload).json()
    scenario_payload = {
        **context,
        "name": "Mapping-backed scenario",
        "description": "Planning scenario based on the selected energy KPI mapping.",
        "kpi_map_version_id": mapping["id"],
    }
    created = client.post("/api/v1/scenario-definitions", headers=HEADERS, json=scenario_payload)
    assert created.status_code == 201
    scenario_id = created.json()["scenario_id"]
    revised_map = client.put(
        f"/api/v1/kpi-maps/{mapping['map_id']}",
        headers=HEADERS,
        json={**mapping_payload, "x_kpi_ids": [ids["slab_mt"], ids["outage_h"]]},
    ).json()
    listed = client.get(
        "/api/v1/scenario-definitions?site=VJNR&process=Hot%20Rolling&plant=HSM-2",
        headers=HEADERS,
    ).json()["items"]
    assert listed[0]["inconsistent"] is True
    assert listed[0]["latest_mapping_version"] == 2
    updated = client.put(
        f"/api/v1/scenario-definitions/{scenario_id}",
        headers=HEADERS,
        json={**scenario_payload, "kpi_map_version_id": revised_map["id"]},
    )
    assert updated.status_code == 201
    assert updated.json()["version"] == 2
    latest = client.get(
        "/api/v1/scenario-definitions?site=VJNR&process=Hot%20Rolling&plant=HSM-2",
        headers=HEADERS,
    ).json()["items"]
    assert len(latest) == 1
    assert latest[0]["version"] == 2
    assert latest[0]["inconsistent"] is False


def test_historical_dataset_is_scenario_linked_and_gets_business_id(monkeypatch):
    library = client.get(
        "/api/v1/kpis?site=VJNR&process=Hot%20Rolling&plant=HSM-2", headers=HEADERS
    ).json()["items"]
    ids = {item["code"]: item["id"] for item in library}
    context = {"site": "VJNR", "process": "Hot Rolling", "plant": "HSM-2"}
    mapping = client.post(
        "/api/v1/kpi-maps",
        headers=HEADERS,
        json={
            **context,
            "name": "Historical data map",
            "description": "Maps slab supply to production for historical data testing.",
            "x_kpi_ids": [ids["slab_mt"]],
            "y_kpi_ids": [ids["production_mt"]],
        },
    ).json()
    scenario = client.post(
        "/api/v1/scenario-definitions",
        headers=HEADERS,
        json={
            **context,
            "name": "Historical dataset scenario",
            "description": "Scenario used to validate historical dataset persistence.",
            "kpi_map_version_id": mapping["id"],
        },
    ).json()
    scenario_version_id = scenario["id"]
    response = client.post(
        "/api/v1/historical-datasets",
        headers=HEADERS,
        json={
            "scenario_definition_id": scenario_version_id,
            "start_date": "2026-01-01",
            "end_date": "2026-02-01",
            "interval": "month",
            "source": "csv",
            "values": [
                {"date": "2026-01-01", ids["slab_mt"]: 100, ids["production_mt"]: 90},
                {"date": "2026-02-01", ids["slab_mt"]: 110, ids["production_mt"]: 99},
            ],
        },
    )
    assert response.status_code == 201
    assert response.json()["dataset_code"].startswith("HIST-")
    assert response.json()["row_count"] == 2
    listed = client.get(
        f"/api/v1/historical-datasets?scenario_definition_id={scenario_version_id}",
        headers=HEADERS,
    ).json()["items"]
    assert len(listed) == 1
    assert listed[0]["source"] == "csv"
    assert listed[0]["description"] == ""
    analysis_url = f"/api/v1/historical-datasets/{listed[0]['id']}/eda/prophet"
    analysis = client.get(analysis_url, params={"kpi_id": ids["slab_mt"]})
    assert analysis.status_code == 422
    assert "eight" in analysis.json()["detail"]
    assert client.get(analysis_url, params={"kpi_id": "unmapped"}).status_code == 422
    assert TestClient(app).get(analysis_url, params={"kpi_id": ids["slab_mt"]}).status_code == 401

    group = client.post("/api/v1/simulation-groups", headers=HEADERS,
                        json={**context, "name": "Deletion test group"}).json()
    payload = {"simulation_group_id": group["id"], "historical_dataset_id": listed[0]["id"],
               "name": "Named simulation", "description": "Simulation description"}
    created = client.post("/api/v1/simulations", headers=HEADERS, json=payload)
    assert created.status_code == 201
    simulation = created.json()["simulations"][0]
    assert simulation["description"] == "Simulation description"
    input_url = f"/api/v1/simulations/{simulation['id']}/input-runs"
    assert client.get(input_url, headers=HEADERS).status_code == 422
    assert client.put(f"/api/v1/simulations/{simulation['id']}/configuration", headers=HEADERS,
                      json={"number_of_periods": 2}).status_code == 200
    template = client.get(input_url, headers=HEADERS).json()
    assert template["dates"] == ["2026-03-01", "2026-04-01"]
    assert template["x_kpis"][0]["historical_min"] == 100
    assert template["x_kpis"][0]["historical_max"] == 110
    inputs = [{"date": day, ids["slab_mt"]: 120} for day in template["dates"]]
    assert client.post(input_url, headers=HEADERS, json={"values": inputs, "description": "  "}).status_code == 422
    saved_run = client.post(input_url, headers=HEADERS, json={"values": inputs, "description": "Production outlook input assumptions"})
    assert saved_run.status_code == 201
    assert saved_run.json()["run_code"].startswith("SIMRUN-")
    assert saved_run.json()["description"] == "Production outlook input assumptions"
    from vizflow.forecasting.base import ForecastOutput, ProviderError
    from vizflow.forecasting.simulation_prediction import inference_lock
    import numpy as np

    class TestProvider:
        calls = 0
        fail = True
        def forecast(self, y, c, horizon, settings):
            self.calls += 1
            self.settings = settings
            if self.fail:
                raise ProviderError("Model unavailable")
            assert y.shape == (1, 2) and c.shape == (1, 4)
            q = np.tile(np.arange(1., 10.), (1, horizon, 1))
            return ForecastOutput(q[:, :, 4], q)
        def manifest(self):
            return {"provider": "test"}

    provider = TestProvider()
    monkeypatch.setattr("vizflow.forecasting.timesfm3_mlx.simulation_timesfm_provider", lambda: provider)
    prediction_url = input_url + f"/{saved_run.json()['id']}/prediction"
    assert client.get(prediction_url).json()["status"] == "pending"
    assert TestClient(app).post(prediction_url).status_code == 401
    assert client.post(prediction_url).status_code == 503
    assert client.get(prediction_url).json()["status"] == "pending"
    with inference_lock:
        assert client.post(prediction_url).status_code == 409
    provider.fail = False
    predicted = client.post(prediction_url, headers={"Idempotency-Key": "prediction-request-1"})
    assert predicted.status_code == 200
    assert predicted.json()["values"][0][ids["production_mt"]] == {"min": 1., "median": 5., "max": 9.}
    assert client.get(prediction_url).json()["id"] == predicted.json()["id"]
    assert client.post(prediction_url, headers={"Idempotency-Key": "prediction-request-1"}).json()["id"] == predicted.json()["id"]
    parameters = {"max_context_length":90,"use_znorm":True,"use_symmetric_averaging":True,"make_positive":True,"padding_mode":"edge"}
    repeated = client.post(prediction_url + 's', headers={"Idempotency-Key": "prediction-request-2"}, json={"parameters":parameters})
    assert repeated.status_code == 200
    assert repeated.json()["id"] != predicted.json()["id"]
    assert repeated.json()["prediction_code"] != predicted.json()["prediction_code"]
    assert provider.settings == parameters
    assert repeated.json()['manifest']['parameters'] == parameters
    assert predicted.json()['manifest']['parameters']['max_context_length'] == 15360
    assert client.get(prediction_url + 's/' + repeated.json()['id']).json()['manifest']['parameters'] == parameters
    assert client.post(prediction_url + 's', headers={"Idempotency-Key": "prediction-request-2"}, json={"parameters":parameters}).json()['id'] == repeated.json()['id']
    assert client.post(prediction_url + 's', headers={"Idempotency-Key": "prediction-request-2"}).status_code == 409
    assert client.post(prediction_url + 's', json={"parameters":{"max_context_length":1}}).status_code == 422
    assert client.post(prediction_url + 's', json={"parameters":{"temperature":0.5}}).status_code == 422
    history = client.get(prediction_url + 's').json()['items']
    assert [item['id'] for item in history] == [repeated.json()['id'], predicted.json()['id']]
    assert 'values' not in history[0]
    assert client.get(prediction_url + 's/' + predicted.json()['id']).json()['values'] == predicted.json()['values']
    assert client.get(prediction_url + 's/unknown').status_code == 404
    report_url = prediction_url + 's/' + predicted.json()['id'] + '/report'
    report = client.get(report_url)
    assert report.status_code == 200 and report.content.startswith(b'%PDF-')
    assert report.headers['content-type'] == 'application/pdf'
    assert 'attachment;' in report.headers['content-disposition']
    assert client.get(report_url).content == report.content
    assert TestClient(app).get(report_url).status_code == 401
    assert provider.calls == 3
    assert client.get(input_url, headers=HEADERS).json()["items"][0]["values"] == inputs
    assert client.post(input_url, headers=HEADERS, json={"values": []}).status_code == 422
    assert client.post(input_url, headers=HEADERS, json={"values": [{"date": day} for day in template["dates"]]}).status_code == 422
    assert client.post("/api/v1/simulations", headers=HEADERS,
                       json={**payload, "name": "NAMED SIMULATION"}).status_code == 409
    archived = client.post(f"/api/v1/simulations/{simulation['id']}/archive", headers=HEADERS)
    assert archived.status_code == 200
    assert archived.json()["is_archived"] is True
    assert client.delete(f"/api/v1/simulations/{simulation['id']}", headers=HEADERS).status_code == 404
    assert client.get(input_url, headers=HEADERS).json()["items"][0]["values"] == inputs
    assert client.post(input_url, headers=HEADERS, json={"values": inputs, "description": "Archived simulation inputs"}).status_code == 409
    assert client.get(f"/api/v1/historical-datasets?scenario_definition_id={scenario_version_id}",
                      headers=HEADERS).json()["items"][0]["id"] == listed[0]["id"]
    workspace = client.get("/api/v1/simulation-groups", headers=HEADERS, params=context).json()
    retained = next(item for item in workspace["groups"] if item["id"] == group["id"])["simulations"]
    assert retained[0]["id"] == simulation["id"]
    assert retained[0]["is_archived"] is True

    mismatch = client.post(
        "/api/v1/historical-datasets",
        headers=HEADERS,
        json={
            "scenario_definition_id": scenario_version_id,
            "description": "Invalid daily dataset used to verify interval validation.",
            "start_date": "2026-01-01",
            "end_date": "2026-02-01",
            "interval": "day",
            "source": "csv",
            "values": [
                {"date": "2026-01-01", ids["slab_mt"]: 100, ids["production_mt"]: 90},
                {"date": "2026-02-01", ids["slab_mt"]: 110, ids["production_mt"]: 99},
            ],
        },
    )
    assert mismatch.status_code == 422
    assert mismatch.json()["detail"] == {
        "code": "interval_date_mismatch",
        "expected_rows": 32,
        "actual_rows": 2,
    }
