from uuid import uuid4

from sqlalchemy import select
from test_identity import session_user

from vizflow.db import SessionLocal
from vizflow.identity import AccessContext, AccessWorkspace
from vizflow.models import KPIDefinition, KPILibraryScope


def test_workspace_assignments_filter_contexts_and_direct_access():
    client, user_id, _, _ = session_user(["library.view", "library.manage", "simulation.view"])
    site = "Workspace-" + uuid4().hex[:8]
    with SessionLocal() as db:
        scopes = [
            KPILibraryScope(unit_id="HSM-2", workspace=w, site=site, process="Hot", plant="One")
            for w in ["Production", "Quality"]
        ]
        db.add_all(scopes)
        db.flush()
        kpis = [
            KPIDefinition(
                unit_id="HSM-2",
                library_scope_id=s.id,
                set_version=1,
                kpi_id="workspace_" + uuid4().hex,
                name="Workspace KPI",
                engineering_unit="MT",
            )
            for s in scopes
        ]
        db.add_all(kpis)
        db.add(AccessContext(user_id=user_id, site=site, process=None, plant=None))
        db.commit()
    config = client.get("/api/v1/kpi-config").json()
    assert [v["value"] for v in config["workspace"]] == ["Production"]
    assert {c["workspace"] for c in config["allowed_contexts"]} == {"Production"}
    assert {k["id"] for k in client.get("/api/v1/kpis").json()["items"]} == {kpis[0].id}
    assert client.get("/api/v1/kpis", headers={"X-Workspace": "Quality"}).status_code == 403
    assert (
        client.patch("/api/v1/kpis/" + kpis[1].id, json={"name": "Unauthorized"}).status_code == 404
    )
    with SessionLocal() as db:
        db.add(AccessWorkspace(user_id=user_id, workspace="Quality"))
        db.commit()
    assert {
        k["id"]
        for k in client.get("/api/v1/kpis", headers={"X-Workspace": "Quality"}).json()["items"]
    } == {kpis[1].id}
    assert client.get("/api/v1/auth/me").json()["workspaces"] == ["Production", "Quality"]
    admin, _, _, _ = session_user(superadmin=True)
    assert kpis[1].id in {
        k["id"]
        for k in admin.get("/api/v1/kpis", headers={"X-Workspace": "Quality"}).json()["items"]
    }


def test_workspace_configuration_and_active_user_validation():
    admin, _, group_id, _ = session_user(superadmin=True)
    name = "Workspace-" + uuid4().hex[:8]
    option = admin.post(
        "/api/v1/kpi-config", json={"kind": "workspace", "value": name, "label": name}
    )
    assert option.status_code == 201
    body = {
        "username": uuid4().hex,
        "display_name": "Workspace user",
        "password": "Secure-Workspace-Password!",
        "group_ids": [group_id],
        "contexts": [{"site": "VJNR"}],
    }
    assert admin.post("/api/v1/admin/users", json=body).status_code == 422
    created = admin.post("/api/v1/admin/users", json={**body, "workspaces": [name, "Quality"]})
    assert created.status_code == 201
    assert set(created.json()["workspaces"]) == {name, "Quality"}
    assert admin.delete("/api/v1/kpi-config/" + option.json()["id"]).status_code == 409


def test_workspace_libraries_can_reuse_business_codes():
    from vizflow.context_access import restrict_session

    site = "Reuse-" + uuid4().hex[:8]
    with SessionLocal() as db:
        scopes = [
            KPILibraryScope(unit_id="HSM-2", site=site, process="Hot", plant="One", workspace=w)
            for w in ["Production", "Quality"]
        ]
        db.add_all(scopes)
        db.flush()
        code = "shared_" + uuid4().hex
        for scope in scopes:
            db.add(
                KPIDefinition(
                    unit_id="HSM-2",
                    library_scope_id=scope.id,
                    set_version=1,
                    kpi_id=code,
                    name="Shared code",
                    engineering_unit="MT",
                )
            )
        db.commit()
    with SessionLocal() as db:
        restrict_session(db, [{"site": site}], ["Quality"], "Quality")
        assert len(list(db.scalars(select(KPIDefinition)))) == 1
