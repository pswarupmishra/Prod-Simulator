from uuid import uuid4
import pytest
from sqlalchemy import select
from fastapi import HTTPException
from vizflow.db import SessionLocal
from vizflow.models import KPILibraryScope, KPIDefinition
from vizflow.identity import AccessContext
from vizflow.context_access import restrict_session
from test_identity import session_user


@pytest.fixture
def context_rows():
    site = "Site-" + uuid4().hex[:8]
    with SessionLocal() as db:
        scopes = [
            KPILibraryScope(unit_id="HSM-2", site=s, process=p, plant=t)
            for s, p, t in [
                (site, "Hot", "One"),
                (site, "Hot", "Two"),
                (site, "Cold", "Three"),
                (site + "-other", "Hot", "One"),
            ]
        ]
        db.add_all(scopes)
        db.flush()
        kpis = [
            KPIDefinition(
                unit_id="HSM-2",
                library_scope_id=s.id,
                set_version=1,
                kpi_id="access_" + uuid4().hex,
                name="Context KPI",
                category="Production",
                data_type="number",
                engineering_unit="MT",
            )
            for s in scopes
        ]
        db.add_all(kpis)
        db.commit()
        return scopes, kpis


@pytest.mark.parametrize(
    "process,plant,count", [(None, None, 3), ("Hot", None, 2), ("Hot", "One", 1)]
)
def test_scope_hierarchy_and_direct_ids(context_rows, process, plant, count):
    scopes, kpis = context_rows
    with SessionLocal() as db:
        restrict_session(db, [dict(site=scopes[0].site, process=process, plant=plant)])
        assert len(list(db.scalars(select(KPILibraryScope)))) == count
        assert len(list(db.scalars(select(KPIDefinition)))) == count
        assert db.get(KPIDefinition, kpis[-1].id) is None
        assert db.get(KPILibraryScope, scopes[-1].id) is None


def test_context_write_boundary(context_rows):
    scopes, _ = context_rows
    with SessionLocal() as db:
        restrict_session(db, [dict(site=scopes[0].site, process="Hot", plant="One")])
        db.add(KPILibraryScope(unit_id="HSM-2", site=scopes[-1].site, process="Cold", plant="New"))
        with pytest.raises(HTTPException) as denied:
            db.flush()
        assert denied.value.status_code == 403


def test_assignment_validation_and_session_revocation():
    admin, _, group_id, _ = session_user(superadmin=True)
    reader, user_id, reader_group, password = session_user(['library.view'])
    with SessionLocal() as db:
        from vizflow.identity import AccessUser
        user = db.get(AccessUser, user_id)
        payload = dict(username=user.username, display_name=user.display_name,
                       group_ids=[reader_group], contexts=[], workspaces=['Production'])
    url = '/api/v1/admin/users/' + user_id
    assert admin.put(url, json=payload).status_code == 422
    assert admin.put(url, json={**payload, 'contexts': [dict(site='VJNR', plant='HSM-2')]}).status_code == 422
    grant = dict(site='VJNR', process=None, plant=None)
    assert admin.put(url, json={**payload, 'contexts': [grant, grant]}).status_code == 422
    assert admin.put(url, json={**payload, 'contexts': [dict(site='unknown-site')]}).status_code == 422
    saved = admin.put(url, json={**payload, 'contexts': [grant]})
    assert saved.status_code == 200
    assert saved.json()['contexts'] == [grant]
    assert reader.get('/api/v1/auth/me').status_code == 401


def test_api_empty_assignments_and_superadmin(context_rows):
    client, user_id, _, _ = session_user(["library.view", "simulation.view"])
    assert client.get("/api/v1/kpis").json()["items"] == []
    assert client.get("/api/v1/simulations").json()["items"] == []
    config = client.get("/api/v1/kpi-config").json()
    assert config["allowed_contexts"] == []
    assert config["site"] == []
    scopes, kpis = context_rows
    with SessionLocal() as db:
        db.add(AccessContext(user_id=user_id, site=scopes[0].site, process="Hot", plant=None))
        db.commit()
    items = client.get("/api/v1/kpis").json()["items"]
    assert {k["id"] for k in items} == {k.id for k in kpis[:2]}
    assert client.get("/api/v1/auth/me").json()["contexts"][0]["site"] == scopes[0].site
    admin, _, _, _ = session_user(["library.view"], superadmin=True)
    assert kpis[-1].id in {k["id"] for k in admin.get("/api/v1/kpis").json()["items"]}


def test_indirect_dataset_and_simulation_access_and_write(context_rows):
    from datetime import date
    from vizflow.models import (
        KPIMap,
        ScenarioDefinition,
        HistoricalDataset,
        SimulationGroup,
        SimulationDefinition,
        SimulationInputRun,
        SimulationRunPrediction,
    )

    scopes, _ = context_rows
    chains = []
    with SessionLocal() as db:
        for scope in (scopes[0], scopes[-1]):
            mapping = KPIMap(
                library_scope_id=scope.id,
                name="Map",
                description="Mapping description",
                x_kpi_ids=[],
                y_kpi_ids=[],
                content_hash=uuid4().hex,
                created_by="test",
            )
            db.add(mapping)
            db.flush()
            scenario = ScenarioDefinition(
                library_scope_id=scope.id,
                kpi_map_version_id=mapping.id,
                name="Scenario",
                description="Scenario description",
                created_by="test",
            )
            db.add(scenario)
            db.flush()
            dataset = HistoricalDataset(
                dataset_code=uuid4().hex,
                scenario_definition_id=scenario.id,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 1, 1),
                interval="day",
                description="History",
                values=[],
                created_by="test",
            )
            group = SimulationGroup(library_scope_id=scope.id, name="Group", created_by="test")
            db.add_all([dataset, group])
            db.flush()
            simulation = SimulationDefinition(
                simulation_group_id=group.id,
                historical_dataset_id=dataset.id,
                name="Simulation",
                created_by="test",
            )
            db.add(simulation)
            db.flush()
            run = SimulationInputRun(
                simulation_id=simulation.id,
                historical_dataset_id=dataset.id,
                run_code=uuid4().hex,
                interval="day",
                number_of_periods=1,
                values=[],
                created_by="test",
            )
            db.add(run)
            db.flush()
            prediction = SimulationRunPrediction(
                input_run_id=run.id,
                prediction_code=uuid4().hex,
                values=[],
                manifest={},
                created_by="test",
            )
            db.add(prediction)
            db.flush()
            chains.append([mapping, scenario, dataset, group, simulation, run, prediction])
        db.commit()
    with SessionLocal() as db:
        restrict_session(db, [dict(site=scopes[0].site, process=None, plant=None)])
        for item in chains[0]:
            assert db.get(type(item), item.id) is not None
        for item in chains[1]:
            assert db.get(type(item), item.id) is None
        db.add(
            SimulationDefinition(
                simulation_group_id=chains[0][3].id,
                historical_dataset_id=chains[1][2].id,
                name="Cross-context",
                created_by="test",
            )
        )
        with pytest.raises(HTTPException):
            db.flush()
