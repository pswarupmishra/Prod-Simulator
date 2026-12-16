"""Named identities and group-based permissions, kept in the primary database."""

import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, select
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base, SessionLocal, DemoSessionLocal, engine
from .models import uuid4, KPIConfigOption, KPILibraryScope

# Stable permission keys are intentionally independent of UI labels and AD groups.
OPERATIONS = [
    (
        "workbook.view",
        "Workbook",
        "Open the planning workbook (available to every signed-in user).",
        "Overview",
    ),
    ("guide.view", "View documentation", "Read Solution Overview, A practical guide (PDF and chapter reader), and User Guide.", "Documentation"),
    (
        "configuration.view",
        "View KPI configuration",
        "View workspaces, sites, processes, plants, categories, types, units and simulation-variable limits.",
        "KPI setup",
    ),
    (
        "configuration.manage",
        "Manage KPI configuration",
        "Add/remove configuration values and update simulation-variable limits.",
        "KPI setup",
    ),
    ("library.view", "View KPI library", "Browse and search context-specific KPIs.", "KPI setup"),
    ("library.manage", "Manage KPI library", "Create and edit KPI definitions.", "KPI setup"),
    (
        "mapping.view",
        "View KPI mappings",
        "Read mappings and their version histories.",
        "KPI setup",
    ),
    (
        "mapping.manage",
        "Create/edit KPI mappings",
        "Save new mappings and new versions.",
        "KPI setup",
    ),
    ("mapping.delete", "Delete KPI mappings", "Delete a saved mapping.", "KPI setup"),
    ("scenario.view", "View scenarios", "Read scenario definitions and versions.", "Planning"),
    (
        "scenario.manage",
        "Create/edit scenarios",
        "Create scenarios and save new versions.",
        "Planning",
    ),
    (
        "dataset.view",
        "Explore data and EDA",
        "Read historical X/Y datasets, details and exploratory analysis.",
        "Planning",
    ),
    (
        "dataset.manage",
        "Create historical datasets",
        "Save entered, generated or uploaded historical data.",
        "Planning",
    ),
    (
        "simulation.view",
        "View simulations",
        "Open Simulations Creation and Simulation List; read groups, datasets, saved run inputs, prediction history, graphs and reports.",
        "Forecast runs",
    ),
    (
        "simulation.manage",
        "Create/configure simulations",
        "Create groups, assign datasets and edit period configuration.",
        "Forecast runs",
    ),
    (
        "simulation.archive",
        "Archive simulations",
        "Archive simulations while retaining their data.",
        "Forecast runs",
    ),
    (
        "input.manage",
        "Create simulation run inputs",
        "Save named future input grids; populate columns manually, by distribution, time-series prediction or Monte Carlo.",
        "Forecast runs",
    ),
    (
        "forecast.run",
        "Execute forecasts",
        "Run/rerun predictions and execute Validation and Segment analysis. Prediction-run parameters are retained.",
        "Forecast runs",
    ),
    (
        "forecast.view",
        "Read forecast results",
        "Read, compare and export backend forecast results.",
        "Forecast runs",
    ),
    (
        "admin.settings",
        "Admin settings",
        "Manage the primary/demo database selector and external PostgreSQL connection settings.",
        "Administration",
    ),
    (
        "demo.manage",
        "Demo setup",
        "View demo status; load the additive public-data example pack, or delete/recreate isolated demo data.",
        "Administration",
    ),
    (
        "users.manage",
        "User and group management",
        "Create named users, assign groups, workspaces and library contexts, and configure operation access.",
        "Administration",
    ),
]
OPERATION_KEYS = {item[0] for item in OPERATIONS}

# Display metadata only: preserve the existing operation keys and group grants.
OPERATION_MENUS = {
    'workbook.view': ['Overview / Workbook'],
    'guide.view': ['Documentation / Solution Overview', 'Documentation / A practical guide', 'Documentation / User Guide'],
    **{key: ['Project settings / KPI configuration'] for key in ['configuration.view','configuration.manage']},
    **{key: ['Project settings / KPI Library'] for key in ['library.view','library.manage']},
    **{key: ['Project settings / KPI Mapping'] for key in ['mapping.view','mapping.manage','mapping.delete']},
    **{key: ['Planning / Scenario Creation'] for key in ['scenario.view','scenario.manage']},
    **{key: ['Planning / Data Creation'] for key in ['dataset.view','dataset.manage']},
    **{key: ['Forecast runs / Simulations Creation', 'Forecast runs / Simulation List'] for key in ['simulation.view','simulation.manage','simulation.archive','input.manage']},
    'forecast.run': ['Forecast runs / Simulation List / Predictions', 'Forecast runs / Simulation List / Validation', 'Forecast runs / Simulation List / Segment analysis'],
    'forecast.view': ['Forecast runs / Forecast results API (no separate menu)'],
    'admin.settings': ['Admin / Admin settings'],
    'demo.manage': ['Admin / Admin settings / Demo setup'],
    'users.manage': ['Admin / User Management'],
}


class AccessUser(Base):
    __tablename__ = "access_users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    display_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superadmin: Mapped[bool] = mapped_column(Boolean, default=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True)
    directory_id: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(
        String(40), default=lambda: datetime.now(timezone.utc).isoformat()
    )
    edited_at: Mapped[str] = mapped_column(
        String(40), default=lambda: datetime.now(timezone.utc).isoformat()
    )


class AccessGroup(Base):
    __tablename__ = "access_groups"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(1000), default="")
    operations: Mapped[list] = mapped_column(JSON, default=list)


class AccessMembership(Base):
    __tablename__ = "access_memberships"
    user_id: Mapped[str] = mapped_column(
        ForeignKey("access_users.id", ondelete="CASCADE"), primary_key=True
    )
    group_id: Mapped[str] = mapped_column(
        ForeignKey("access_groups.id", ondelete="CASCADE"), primary_key=True
    )


class AccessSession(Base):
    __tablename__ = "access_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("access_users.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[int] = mapped_column(Integer)


class AccessContext(Base):
    __tablename__ = "access_contexts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    user_id: Mapped[str] = mapped_column(ForeignKey("access_users.id", ondelete="CASCADE"), index=True)
    site: Mapped[str] = mapped_column(String(100))
    process: Mapped[str | None] = mapped_column(String(100), nullable=True)
    plant: Mapped[str | None] = mapped_column(String(100), nullable=True)


class AccessWorkspace(Base):
    __tablename__ = "access_workspaces"
    user_id: Mapped[str] = mapped_column(ForeignKey("access_users.id", ondelete="CASCADE"), primary_key=True)
    workspace: Mapped[str] = mapped_column(String(100), primary_key=True)


def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000).hex()
    return f"pbkdf2_sha256$600000${salt}${digest}"


def verify_password(password, encoded):
    try:
        _, iterations, salt, expected = encoded.split("$")
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), salt.encode(), int(iterations)
        ).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def validate_password(password):
    if len(password) < 12 or len(password) > 128:
        raise HTTPException(422, "Use a password between 12 and 128 characters.")


def initialize_identity():
    tables = [
        AccessUser.__table__,
        AccessGroup.__table__,
        AccessMembership.__table__,
        AccessSession.__table__,
        AccessContext.__table__,
        AccessWorkspace.__table__,
    ]
    Base.metadata.create_all(engine, tables=tables)
    with SessionLocal() as db:
        if not db.scalar(select(AccessUser).where(AccessUser.is_superadmin.is_(True))):
            password = os.getenv("VIZFLOW_BOOTSTRAP_PASSWORD", "ChangeMe@123!")
            validate_password(password)
            db.add(
                AccessUser(
                    username="superadmin",
                    display_name="Super Administrator",
                    password_hash=hash_password(password),
                    is_superadmin=True,
                )
            )
            if not db.scalar(select(AccessGroup.id).limit(1)):
                viewers = {key for key in OPERATION_KEYS if key.endswith(".view")}
                starter_groups = [
                    ("Viewers", "Browse planning setup, datasets and simulation results.", viewers),
                    (
                        "KPI Stewards",
                        "Maintain KPI configuration, definitions and mappings.",
                        {
                            "workbook.view",
                            "guide.view",
                            "configuration.view",
                            "configuration.manage",
                            "library.view",
                            "library.manage",
                            "mapping.view",
                            "mapping.manage",
                            "mapping.delete",
                        },
                    ),
                    (
                        "Planners",
                        "Build scenarios, historical datasets and simulation inputs.",
                        viewers
                        | {
                            "scenario.manage",
                            "dataset.manage",
                            "simulation.manage",
                            "simulation.archive",
                            "input.manage",
                            "forecast.run",
                        },
                    ),
                    (
                        "Access Administrators",
                        "Manage named users and non-administration groups.",
                        {"workbook.view", "guide.view", "admin.settings", "users.manage"},
                    ),
                ]
                for name, description, operations in starter_groups:
                    db.add(
                        AccessGroup(
                            name=name, description=description, operations=sorted(operations)
                        )
                    )
            db.commit()


def permissions(db, user):
    if user.is_superadmin:
        return set(OPERATION_KEYS)
    result = {"workbook.view"}
    for group in db.scalars(
        select(AccessGroup).join(AccessMembership).where(AccessMembership.user_id == user.id)
    ):
        result.update(group.operations)
    return result


def user_record(db, user):
    groups = list(
        db.scalars(
            select(AccessGroup).join(AccessMembership).where(AccessMembership.user_id == user.id)
        )
    )
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "is_active": user.is_active,
        "is_superadmin": user.is_superadmin,
        "must_change_password": user.must_change_password,
        "directory_id": user.directory_id,
        "created_at": user.created_at,
        "edited_at": user.edited_at,
        "group_ids": [g.id for g in groups],
        "groups": [g.name for g in groups],
        "operations": sorted(permissions(db, user)),
        "contexts": [{"site": c.site, "process": c.process, "plant": c.plant}
                     for c in db.scalars(select(AccessContext).where(AccessContext.user_id == user.id))],
        "workspaces": list(db.scalars(select(AccessWorkspace.workspace).where(AccessWorkspace.user_id == user.id).order_by(AccessWorkspace.workspace))),
    }


def current_identity(request: Request):
    token = request.cookies.get("vizflow_session", "")
    if not token:
        raise HTTPException(401, "Sign in to continue.")
    with SessionLocal() as db:
        session = db.get(AccessSession, hashlib.sha256(token.encode()).hexdigest())
        if not session or session.expires_at <= int(time.time()):
            raise HTTPException(401, "Your session has expired. Sign in again.")
        user = db.get(AccessUser, session.user_id)
        if not user or not user.is_active:
            raise HTTPException(401, "This account is inactive.")
        return user_record(db, user)


def ready_identity(request: Request):
    user = current_identity(request)
    if user["must_change_password"]:
        raise HTTPException(403, "Change your temporary password before continuing.")
    return user


def identity_admin(request: Request):
    user = ready_identity(request)
    if "users.manage" not in user["operations"]:
        raise HTTPException(403, "User management access is required.")
    return user


def required_operation(path, method):
    """Fail closed: every business endpoint must map to an operation."""
    resource = path.removeprefix("/api/v1/").split("/")[0]
    read = method in {"GET", "HEAD"}
    if resource == "demo":
        return "demo.manage"
    if resource in {"kpi-config", "simulation-variables"}:
        return "configuration.view" if read else "configuration.manage"
    if resource in {"kpis", "units"}:
        return "library.view" if read else "library.manage"
    if resource == "kpi-maps":
        return (
            "mapping.view" if read else "mapping.delete" if method == "DELETE" else "mapping.manage"
        )
    if resource == "scenario-definitions":
        return "scenario.view" if read else "scenario.manage"
    if resource == "historical-datasets":
        return "dataset.view" if read else "dataset.manage"
    if resource in {"simulations", "simulation-groups"}:
        if path.endswith(("/prediction", "/predictions", "/segment-analysis", "/validation")):
            return "simulation.view" if read else "forecast.run"
        if read:
            return "simulation.view"
        if path.endswith("/archive"):
            return "simulation.archive"
        if path.endswith(("/input-runs", "/predictor-series")):
            return "input.manage"
        return "simulation.manage"
    if resource in {"scenarios", "revisions"}:
        return "scenario.view" if read else "forecast.run"
    if resource in {"runs", "compare"}:
        return "forecast.view" if read else "forecast.run"
    return None


def authorize_business(request: Request):
    user = ready_identity(request)
    operation = required_operation(request.url.path, request.method)
    # Context dropdowns are shared prerequisites, not a grant to edit configuration.
    context_read = request.url.path == "/api/v1/kpi-config" and request.method == "GET"
    if not operation or (operation not in user["operations"] and not context_read):
        raise HTTPException(403, {"code": "operation_denied", "operation": operation})
    return user


router = APIRouter(prefix="/api/v1")


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


class PasswordBody(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class GroupBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    operations: list[str]


class UserBody(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    display_name: str = Field(min_length=1, max_length=160)
    password: str | None = Field(default=None, max_length=128)
    group_ids: list[str]
    is_active: bool = True
    directory_id: str | None = Field(default=None, max_length=200)
    contexts: list[dict[str, str | None]] = Field(default_factory=list, max_length=200)
    workspaces: list[str] = Field(default_factory=list, max_length=200)


@router.post("/auth/login")
def login(body: LoginBody, response: Response):
    with SessionLocal() as db:
        user = db.scalar(
            select(AccessUser).where(AccessUser.username == body.username.strip().casefold())
        )
        now = int(time.time())
        if user and user.locked_until > now:
            raise HTTPException(429, "Too many attempts. Try again in 15 minutes.")
        valid = (
            verify_password(body.password, user.password_hash)
            if user
            else verify_password(body.password, "pbkdf2_sha256$600000$invalid$invalid")
        )
        if not user or not valid or not user.is_active:
            if user:
                user.failed_attempts += 1
                if user.failed_attempts >= 5:
                    user.locked_until = now + 900
                    user.failed_attempts = 0
                db.commit()
            raise HTTPException(401, "Invalid username or password.")
        user.failed_attempts = 0
        user.locked_until = 0
        token = secrets.token_urlsafe(48)
        db.add(
            AccessSession(
                token_hash=hashlib.sha256(token.encode()).hexdigest(),
                user_id=user.id,
                expires_at=now + 28800,
            )
        )
        db.commit()
        response.set_cookie(
            "vizflow_session",
            token,
            httponly=True,
            samesite="strict",
            secure=os.getenv("VIZFLOW_SECURE_COOKIES", "false").lower() == "true",
            max_age=28800,
        )
        return user_record(db, user)


@router.get("/auth/me")
def me(user=Depends(current_identity)):
    return user


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response):
    with SessionLocal() as db:
        session = db.get(
            AccessSession,
            hashlib.sha256(request.cookies.get("vizflow_session", "").encode()).hexdigest(),
        )
        if session:
            db.delete(session)
            db.commit()
    response.delete_cookie("vizflow_session")


@router.post("/auth/password")
def change_password(
    body: PasswordBody, request: Request, response: Response, identity=Depends(current_identity)
):
    validate_password(body.new_password)
    with SessionLocal() as db:
        user = db.get(AccessUser, identity["id"])
        if not verify_password(body.current_password, user.password_hash):
            raise HTTPException(400, "Current password is incorrect.")
        if verify_password(body.new_password, user.password_hash):
            raise HTTPException(422, "Choose a different password.")
        user.password_hash = hash_password(body.new_password)
        user.must_change_password = False
        user.edited_at = datetime.now(timezone.utc).isoformat()
        for session in db.scalars(select(AccessSession).where(AccessSession.user_id == user.id)):
            db.delete(session)
        token = secrets.token_urlsafe(48)
        db.add(
            AccessSession(
                token_hash=hashlib.sha256(token.encode()).hexdigest(),
                user_id=user.id,
                expires_at=int(time.time()) + 28800,
            )
        )
        db.commit()
        response.set_cookie(
            "vizflow_session",
            token,
            httponly=True,
            samesite="strict",
            secure=os.getenv("VIZFLOW_SECURE_COOKIES", "false").lower() == "true",
            max_age=28800,
        )
        return user_record(db, user)


@router.get("/admin/access")
def access_catalogue(identity=Depends(identity_admin)):
    with SessionLocal() as db:
        return {
            "operations": [
                {"key": key, "name": name, "description": desc,
                 "section": 'Project settings' if section=='KPI setup' else 'Admin' if section=='Administration' else section,
                 "menus": OPERATION_MENUS[key]}
                for key, name, desc, section in OPERATIONS
            ],
            "groups": [
                {
                    "id": g.id,
                    "name": g.name,
                    "description": g.description,
                    "operations": g.operations,
                }
                for g in db.scalars(select(AccessGroup).order_by(AccessGroup.name))
            ],
            "users": [
                user_record(db, u)
                for u in db.scalars(select(AccessUser).order_by(AccessUser.username))
            ],
            "context_options": context_options(),
        }


def context_options():
    """Stable business dimension values; grants apply in primary and demo mode."""
    from sqlalchemy import inspect
    options = {kind: set() for kind in ('site', 'process', 'plant', 'workspace')}
    for factory in (SessionLocal, DemoSessionLocal):
        with factory() as db:
            if not inspect(db.bind).has_table('kpi_config_options'):
                continue
            if factory is DemoSessionLocal and inspect(db.bind).has_table('kpi_library_scopes') and 'workspace' not in {c['name'] for c in inspect(db.bind).get_columns('kpi_library_scopes')}:
                from .db import ensure_demo_schema_compatibility
                ensure_demo_schema_compatibility()
            for row in db.scalars(select(KPIConfigOption).where(KPIConfigOption.kind.in_(options))):
                options[row.kind].add(row.value)
            if inspect(db.bind).has_table('kpi_library_scopes'):
                for scope in db.scalars(select(KPILibraryScope)):
                    for kind in options:
                        options[kind].add(getattr(scope, kind))
    return {kind: sorted(values) for kind, values in options.items()}


@router.post("/admin/groups", status_code=201)
@router.put("/admin/groups/{group_id}")
def save_group(body: GroupBody, group_id: str | None = None, identity=Depends(identity_admin)):
    name = body.name.strip()
    if not name or not body.operations or not set(body.operations) <= OPERATION_KEYS:
        raise HTTPException(422, "Enter a group name and select at least one valid operation.")
    with SessionLocal() as db:
        group = db.get(AccessGroup, group_id) if group_id else AccessGroup()
        if not group:
            raise HTTPException(404, "Group not found.")
        if any(
            g.id != group_id and g.name.casefold() == name.casefold()
            for g in db.scalars(select(AccessGroup))
        ):
            raise HTTPException(409, "A group with this name already exists.")
        # Only superadmin can delegate administration authority.
        if not identity["is_superadmin"] and (
            "users.manage" in body.operations or (group_id and "users.manage" in group.operations)
        ):
            raise HTTPException(403, "Only superadmin can manage administration groups.")
        group.name, group.description, group.operations = (
            name,
            body.description.strip(),
            sorted(set(body.operations)),
        )
        db.add(group)
        db.commit()
        return {"id": group.id}


@router.post("/admin/users", status_code=201)
@router.put("/admin/users/{user_id}")
def save_user(body: UserBody, user_id: str | None = None, identity=Depends(identity_admin)):
    username, display_name = body.username.strip().casefold(), body.display_name.strip()
    if not username or not display_name or not body.group_ids:
        raise HTTPException(422, "Enter a username, display name and at least one group.")
    with SessionLocal() as db:
        contexts = []
        options = context_options()
        workspaces = sorted(set(body.workspaces))
        if (body.is_active and not workspaces) or not set(workspaces) <= set(options['workspace']):
            raise HTTPException(422, "Assign at least one configured workspace to an active user.")
        for context in body.contexts:
            site = (context.get("site") or "").strip()
            process = (context.get("process") or "").strip() or None
            plant = (context.get("plant") or "").strip() or None
            if not site or (plant and not process) or any(len(v or "") > 100 for v in (site, process, plant)):
                raise HTTPException(422, "Each context requires a site; plant access also requires a process.")
            if (site, process, plant) in contexts:
                raise HTTPException(422, "Duplicate context assignment.")
            if any(value and value not in options[kind] for kind, value in
                   [('site', site), ('process', process), ('plant', plant)]):
                raise HTTPException(422, "Select configured site, process and plant values.")
            contexts.append((site, process, plant))
        user = db.get(AccessUser, user_id) if user_id else AccessUser()
        if not user:
            raise HTTPException(404, "User not found.")
        if user.is_superadmin:
            raise HTTPException(403, "The built-in superadmin account is protected.")
        groups = list(
            db.scalars(select(AccessGroup).where(AccessGroup.id.in_(set(body.group_ids))))
        )
        if len(groups) != len(set(body.group_ids)):
            raise HTTPException(422, "A selected group no longer exists.")
        existing_admin = user_id and "users.manage" in permissions(db, user)
        if not identity["is_superadmin"] and (
            existing_admin or any("users.manage" in g.operations for g in groups)
        ):
            raise HTTPException(403, "Only superadmin can assign or change administration users.")
        if user_id == identity["id"]:
            raise HTTPException(403, "Ask another administrator to change your account or groups.")
        if body.is_active and not body.contexts:
            raise HTTPException(422, "Assign at least one library context to an active user.")
        duplicate = db.scalar(
            select(AccessUser).where(
                AccessUser.username == username, AccessUser.id != (user_id or "")
            )
        )
        if duplicate:
            raise HTTPException(409, "This username already exists.")
        directory_id = (body.directory_id or "").strip() or None
        if directory_id and db.scalar(
            select(AccessUser).where(
                AccessUser.directory_id == directory_id, AccessUser.id != (user_id or "")
            )
        ):
            raise HTTPException(409, "This directory identity is already mapped to another user.")
        if body.password or not user_id:
            if not body.password:
                raise HTTPException(422, "Provide an initial password.")
            validate_password(body.password)
            user.password_hash = hash_password(body.password)
            user.must_change_password = True
            user.failed_attempts = 0
            user.locked_until = 0
        user.username, user.display_name, user.is_active, user.directory_id = (
            username,
            display_name,
            body.is_active,
            directory_id,
        )
        user.edited_at = datetime.now(timezone.utc).isoformat()
        db.add(user)
        db.flush()
        for membership in db.scalars(
            select(AccessMembership).where(AccessMembership.user_id == user.id)
        ):
            db.delete(membership)
        db.flush()
        for context in db.scalars(select(AccessContext).where(AccessContext.user_id == user.id)):
            db.delete(context)
        for site, process, plant in contexts:
            db.add(AccessContext(user_id=user.id, site=site, process=process, plant=plant))
        for assignment in db.scalars(select(AccessWorkspace).where(AccessWorkspace.user_id == user.id)):
            db.delete(assignment)
        db.flush()
        for workspace in workspaces:
            db.add(AccessWorkspace(user_id=user.id, workspace=workspace))
        for group in groups:
            db.add(AccessMembership(user_id=user.id, group_id=group.id))
        for session in db.scalars(select(AccessSession).where(AccessSession.user_id == user.id)):
            db.delete(session)
        db.commit()
        return user_record(db, user)
