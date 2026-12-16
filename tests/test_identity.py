from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from vizflow.db import SessionLocal
from vizflow.identity import (
    OPERATION_KEYS,
    AccessGroup,
    AccessMembership,
    AccessSession,
    AccessUser,
    AccessWorkspace,
    hash_password,
)
from vizflow.main import app


def session_user(operations=(), superadmin=False, temporary=False):
    name = "identity-" + uuid4().hex
    password = "Secure-Test-Password-2026!"
    with SessionLocal() as db:
        group = AccessGroup(name=name, operations=list(operations), description="Access test")
        user = AccessUser(
            username=name,
            display_name="Access test user",
            password_hash=hash_password(password),
            is_superadmin=superadmin,
            must_change_password=temporary,
        )
        db.add_all([group, user])
        db.flush()
        db.add(AccessMembership(user_id=user.id, group_id=group.id))
        db.add(AccessWorkspace(user_id=user.id, workspace='Production'))
        db.commit()
        user_id, group_id = user.id, group.id
    client = TestClient(app)
    assert (
        client.post("/api/v1/auth/login", json={"username": name, "password": password}).status_code
        == 200
    )
    return client, user_id, group_id, password


def test_anonymous_and_spoofed_headers_are_rejected():
    client = TestClient(app)
    assert (
        client.get(
            "/api/v1/kpis", headers={"X-Role": "admin", "X-User-Id": "superadmin"}
        ).status_code
        == 401
    )
    assert client.get("/api/v1/admin/access").status_code == 401
    assert client.get("/api/v1/health").status_code == 200


def test_simulation_read_access_does_not_grant_prediction_execution():
    client, _, _, _ = session_user(["simulation.view"])
    assert client.post("/api/v1/simulations/unknown/input-runs/unknown/prediction").status_code == 403
    assert client.post("/api/v1/simulations/unknown/input-runs/unknown/predictions").status_code == 403


def test_temporary_password_gate_session_rotation_and_logout():
    client, _user_id, _, password = session_user(["library.view"], temporary=True)
    assert client.get("/api/v1/kpis").status_code == 403
    token = client.cookies.get("vizflow_session")
    assert (
        client.post(
            "/api/v1/auth/password", json={"current_password": password, "new_password": "short"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/auth/password",
            json={"current_password": password, "new_password": "Replacement-Password-2026!"},
        ).status_code
        == 200
    )
    assert client.cookies.get("vizflow_session") != token
    assert client.get("/api/v1/kpis").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/kpis").status_code == 401


def test_group_union_and_server_side_write_denial_in_both_modes():
    client, user_id, group_id, _ = session_user(["library.view"])
    for mode in ("primary", "demo"):
        assert client.get("/api/v1/kpis", headers={"X-Data-Mode": mode}).status_code == 200
        assert (
            client.post(
                "/api/v1/kpis", json={}, headers={"X-Role": "admin", "X-Data-Mode": mode}
            ).status_code
            == 403
        )
    assert client.get("/api/v1/kpi-maps").status_code == 403
    with SessionLocal() as db:
        other = AccessGroup(name=uuid4().hex, operations=["mapping.view"])
        db.add(other)
        db.flush()
        db.add(AccessMembership(user_id=user_id, group_id=other.id))
        db.commit()
    assert (
        client.get(
            "/api/v1/kpi-maps", params={"site": "VJNR", "process": "Hot Rolling", "plant": "HSM-2"}
        ).status_code
        == 200
    )
    with SessionLocal() as db:
        db.get(AccessGroup, group_id).operations = []
        db.commit()
    assert client.get("/api/v1/kpis").status_code == 403


def test_superadmin_and_group_user_administration():
    admin, _, _, _ = session_user(superadmin=True)
    assert set(admin.get("/api/v1/auth/me").json()["operations"]) == OPERATION_KEYS
    name = "Readers " + uuid4().hex
    body = {
        "name": name,
        "description": "Library readers",
        "operations": ["library.view", "guide.view"],
    }
    response = admin.post("/api/v1/admin/groups", json=body)
    assert response.status_code == 201
    group = response.json()["id"]
    assert (
        admin.post("/api/v1/admin/groups", json={**body, "name": name.upper()}).status_code == 409
    )
    assert (
        admin.post(
            "/api/v1/admin/groups",
            json={**body, "name": uuid4().hex, "operations": ["unknown.permission"]},
        ).status_code
        == 422
    )
    user = {
        "username": "reader-" + uuid4().hex,
        "display_name": "A Reader",
        "password": "Initial-Reader-Password!",
        "group_ids": [group],
        "directory_id": "AD-" + uuid4().hex,
        "contexts": [{"site": "VJNR", "process": None, "plant": None}],
        "workspaces": ["Production"],
    }
    created = admin.post("/api/v1/admin/users", json=user)
    assert created.status_code == 201
    data = created.json()
    assert data["must_change_password"]
    assert "password_hash" not in data
    assert admin.post("/api/v1/admin/users", json=user).status_code == 409
    assert (
        admin.post("/api/v1/admin/users", json={**user, "username": uuid4().hex}).status_code == 409
    )
    reader = TestClient(app)
    assert (
        reader.post(
            "/api/v1/auth/login", json={"username": user["username"], "password": user["password"]}
        ).status_code
        == 200
    )
    assert (
        admin.put(
            "/api/v1/admin/users/" + data["id"], json={**user, "password": None, "is_active": False}
        ).status_code
        == 200
    )
    assert reader.get("/api/v1/auth/me").status_code == 401
    assert (
        admin.get("/api/v1/admin/access", headers={"X-Data-Mode": "demo"}).json()["users"]
        == admin.get("/api/v1/admin/access").json()["users"]
    )


def test_non_superadmin_cannot_delegate_admin_or_edit_superadmin():
    admin, admin_id, _, _ = session_user(superadmin=True)
    manager, _, _, _ = session_user(["users.manage"])
    response = manager.post(
        "/api/v1/admin/groups", json={"name": uuid4().hex, "operations": ["users.manage"]}
    )
    assert response.status_code == 403
    group = admin.post(
        "/api/v1/admin/groups", json={"name": uuid4().hex, "operations": ["users.manage"]}
    ).json()["id"]
    payload = {
        "username": uuid4().hex,
        "display_name": "Elevated user",
        "workspaces": ["Production"],
        "password": "Temporary-Password-2026",
        "group_ids": [group],
    }
    assert manager.post("/api/v1/admin/users", json=payload).status_code == 403
    assert admin.put("/api/v1/admin/users/" + admin_id, json=payload).status_code == 403


def test_disabled_user_and_expired_session_and_login_lockout():
    client, user_id, _, password = session_user(["library.view"])
    with SessionLocal() as db:
        username = db.get(AccessUser, user_id).username
        for session in db.scalars(select(AccessSession).where(AccessSession.user_id == user_id)):
            session.expires_at = 0
        db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401
    for _ in range(5):
        assert (
            client.post(
                "/api/v1/auth/login", json={"username": username, "password": "wrong"}
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/api/v1/auth/login", json={"username": username, "password": password}
        ).status_code
        == 429
    )
def test_operation_menu_metadata_covers_current_navigation_without_new_grants():
    from vizflow.identity import OPERATION_KEYS, OPERATION_MENUS
    assert set(OPERATION_MENUS)==OPERATION_KEYS
    assert 'Documentation / A practical guide' in OPERATION_MENUS['guide.view']
    assert OPERATION_MENUS['demo.manage']==['Admin / Admin settings / Demo setup']
    assert any('Validation' in path for path in OPERATION_MENUS['forecast.run'])
