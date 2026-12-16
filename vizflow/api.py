import hashlib
import io
import math
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Response, UploadFile, Request
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .auth import Principal, principal
from .forecasting.model_parameters import PredictionOptions, ModelParameters
from .forecasting.segment_analysis import SegmentOptions, ValidationOptions
from .forecasting.predictor_series import PredictorSeriesOptions
from .db import get_db
from .demo import demo_status, reset_demo_database
from .models import (
    Forecast,
    HistoricalDataset,
    KPIConfigOption,
    KPIDefinition,
    KPILibraryScope,
    KPIMap,
    Observation,
    PlanCell,
    Run,
    RunStatus,
    ScenarioDefinition,
    ScenarioRevision,
    SimulationDefinition,
    SimulationGroup,
    SimulationInputRun,
    SimulationRunPrediction,
    SimulationVariableConfig,
    Snapshot,
)
from .schemas import (
    HistoricalDatasetCreate,
    KPIConfigCreate,
    KPICreate,
    KPIMapCreate,
    KPIUpdate,
    RevisionCreate,
    RunCreate,
    ScenarioCreate,
    ScenarioDefinitionCreate,
    SimulationConfigurationUpdate,
    SimulationDefinitionCreate,
    SimulationGroupCreate,
    SimulationInputRunCreate,
    SimulationVariableConfigCreate,
)
from .services import assert_unit, catalogue, create_snapshot, validate_revision

router = APIRouter(prefix="/api/v1")
from .database_admin import router as database_admin_router
router.include_router(database_admin_router)


def kpi_record(kpi: KPIDefinition):
    return {
        "id": kpi.id,
        "code": kpi.kpi_id,
        "name": kpi.name,
        "category": kpi.category,
        "data_type": kpi.data_type,
        "unit": kpi.engineering_unit,
        "min_value": kpi.lower_bound,
        "max_value": kpi.upper_bound,
        "average_value": kpi.average_value,
        "aggregation": kpi.aggregation,
    }


def revision_scope(db: Session, revision_id: str, who: Principal):
    revision = db.get(ScenarioRevision, revision_id)
    if not revision:
        raise HTTPException(404, "revision not found")
    snap = db.get(Snapshot, revision.snapshot_id)
    assert_unit(who.units, snap.unit_id)
    return revision, snap


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/demo/status")
def get_demo_status(who: Principal = Depends(principal)):
    who.require("planner", "admin")
    return demo_status()


@router.post("/demo/recreate")
def recreate_demo_data(who: Principal = Depends(principal)):
    who.require("planner", "admin")
    return reset_demo_database(seed=True)


@router.post('/demo/public-examples')
def load_public_examples(who: Principal = Depends(principal)):
    who.require('planner', 'admin')
    from .public_demo import load_public_pack
    try:
        return load_public_pack()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post('/demo/public-operations')
def load_public_operations(who: Principal = Depends(principal)):
    who.require('planner', 'admin')
    from .public_demo import load_operations_pack
    try:
        return load_operations_pack()
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.delete("/demo/data")
def delete_demo_data(who: Principal = Depends(principal)):
    who.require("planner", "admin")
    return reset_demo_database(seed=False)


@router.get("/kpi-config")
def list_kpi_config(
    request: Request,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    assert_unit(who.units, unit_id)
    rows = list(
        db.scalars(
            select(KPIConfigOption)
            .where(KPIConfigOption.unit_id == unit_id)
            .order_by(KPIConfigOption.kind, KPIConfigOption.label)
        )
    )
    grouped = {"category": [], "data_type": [], "unit": [], "site": [], "process": [], "plant": [], "workspace": []}
    for row in rows:
        grouped[row.kind].append({"id": row.id, "value": row.value, "label": row.label})
    from .identity import ready_identity
    identity = ready_identity(request)
    if not identity['is_superadmin']:
        contexts = [dict(workspace=s.workspace,site=s.site, process=s.process, plant=s.plant)
                    for s in db.scalars(select(KPILibraryScope))]
        grouped['allowed_contexts'] = contexts
        grouped['workspace'] = [v for v in grouped['workspace'] if v['value'] in identity['workspaces']]
        for kind in ('site', 'process', 'plant'):
            values = {c[kind] for c in contexts}
            grouped[kind] = [v for v in grouped[kind] if v['value'] in values]
    simulation = db.scalar(
        select(SimulationVariableConfig).where(
            SimulationVariableConfig.unit_id == unit_id,
            SimulationVariableConfig.is_latest.is_(True),
        )
    )
    grouped["simulation_variables"] = {
        "version": simulation.version if simulation else 1,
        "max_x": simulation.max_x if simulation else 10,
        "max_y": simulation.max_y if simulation else 10,
        "created_at": simulation.created_at if simulation else None,
        "edited_at": simulation.edited_at if simulation else None,
    }
    return grouped


@router.put("/simulation-variables")
def update_simulation_variables(
    body: SimulationVariableConfigCreate,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    current = db.scalar(
        select(SimulationVariableConfig).where(
            SimulationVariableConfig.unit_id == unit_id,
            SimulationVariableConfig.is_latest.is_(True),
        )
    )
    if (current and current.max_x == body.max_x and current.max_y == body.max_y) or (
        current is None and body.max_x == 10 and body.max_y == 10
    ):
        raise HTTPException(409, detail={"code": "no_simulation_variable_changes"})
    if current:
        current.is_latest = False
    version = SimulationVariableConfig(
        unit_id=unit_id,
        version=(current.version + 1) if current else 2,
        max_x=body.max_x,
        max_y=body.max_y,
        created_by=who.user_id,
        created_at=current.created_at if current else datetime.now(timezone.utc),
        edited_at=datetime.now(timezone.utc),
    )
    db.add(version)
    db.commit()
    return {
        "id": version.id,
        "version": version.version,
        "max_x": version.max_x,
        "max_y": version.max_y,
        "created_at": version.created_at,
        "edited_at": version.edited_at,
    }


@router.post("/kpi-config", status_code=201)
def create_kpi_config(
    body: KPIConfigCreate,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    exists = db.scalar(
        select(KPIConfigOption.id).where(
            KPIConfigOption.unit_id == unit_id,
            KPIConfigOption.kind == body.kind,
            KPIConfigOption.value == body.value,
        )
    )
    if exists:
        raise HTTPException(409, detail={"code": "duplicate_config_option"})
    option = KPIConfigOption(unit_id=unit_id, kind=body.kind, value=body.value, label=body.label)
    db.add(option)
    db.commit()
    return {"id": option.id, "kind": option.kind, "value": option.value, "label": option.label}


@router.delete("/kpi-config/{option_id}", status_code=204)
def delete_kpi_config(
    option_id: str,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    option = db.get(KPIConfigOption, option_id)
    if not option:
        raise HTTPException(404, "Configuration option not found")
    assert_unit(who.units, option.unit_id)
    if option.kind in {"site", "process", "plant", "workspace"}:
        field = getattr(KPILibraryScope, option.kind)
        in_use = db.connection().scalar(
            select(KPILibraryScope.id).where(
                KPILibraryScope.unit_id == option.unit_id, field == option.value
            ).limit(1)
        )
    else:
        field = {
            "category": KPIDefinition.category,
            "data_type": KPIDefinition.data_type,
            "unit": KPIDefinition.engineering_unit,
        }[option.kind]
        in_use = db.connection().scalar(
            select(KPIDefinition.id).where(
                KPIDefinition.unit_id == option.unit_id, field == option.value
            ).limit(1)
        )
    if option.kind == 'workspace':
        from .identity import AccessWorkspace
        from .db import SessionLocal
        with SessionLocal() as identities:
            in_use = in_use or identities.scalar(select(AccessWorkspace.user_id).where(AccessWorkspace.workspace == option.value).limit(1))
    if in_use:
        raise HTTPException(409, detail={"code": "config_option_in_use"})
    db.delete(option)
    db.commit()
    return Response(status_code=204)


@router.get("/kpis")
def list_kpis(
    q: str | None = None,
    category: str | None = None,
    data_type: str | None = None,
    site: str | None = None,
    process: str | None = None,
    plant: str | None = None,
    unit_id: str = "HSM-2",
    set_version: int = 1,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    assert_unit(who.units, unit_id)
    query = select(KPIDefinition).where(
        KPIDefinition.unit_id == unit_id, KPIDefinition.set_version == set_version
    )
    if site and process and plant:
        scope_id = db.scalar(
            select(KPILibraryScope.id).where(
                KPILibraryScope.unit_id == unit_id,
                KPILibraryScope.site == site,
                KPILibraryScope.process == process,
                KPILibraryScope.plant == plant,
            )
        )
        if not scope_id:
            return {"items": [], "total": 0, "filters": {"categories": [], "data_types": []}}
        query = query.where(KPIDefinition.library_scope_id == scope_id)
    if q:
        term = f"%{q.strip()}%"
        query = query.where(
            or_(
                KPIDefinition.name.ilike(term),
                KPIDefinition.kpi_id.ilike(term),
                KPIDefinition.category.ilike(term),
            )
        )
    if category:
        query = query.where(KPIDefinition.category == category)
    if data_type:
        query = query.where(KPIDefinition.data_type == data_type)
    rows = list(db.scalars(query.order_by(KPIDefinition.name)))
    all_rows = list(
        db.scalars(
            select(KPIDefinition).where(
                KPIDefinition.unit_id == unit_id, KPIDefinition.set_version == set_version
            )
        )
    )
    return {
        "items": [kpi_record(kpi) for kpi in rows],
        "total": len(rows),
        "filters": {
            "categories": sorted({k.category for k in all_rows}),
            "data_types": sorted({k.data_type for k in all_rows}),
        },
    }


def find_library_scope(db: Session, unit_id: str, site: str, process: str, plant: str):
    return db.scalar(
        select(KPILibraryScope).where(
            KPILibraryScope.unit_id == unit_id,
            KPILibraryScope.site == site,
            KPILibraryScope.process == process,
            KPILibraryScope.plant == plant,
        )
    )


def map_record(item: KPIMap, definitions: dict[str, dict]):
    return {
        "id": item.id,
        "map_id": item.map_id,
        "version": item.version,
        "name": item.name,
        "description": item.description,
        "x_kpis": [definitions[kpi_id] for kpi_id in item.x_kpi_ids if kpi_id in definitions],
        "y_kpis": [definitions[kpi_id] for kpi_id in item.y_kpi_ids if kpi_id in definitions],
        "created_by": item.created_by,
        "created_at": item.created_at,
        "edited_at": item.edited_at,
    }


def validate_map_body(db: Session, scope: KPILibraryScope, body: KPIMapCreate):
    limits = db.scalar(
        select(SimulationVariableConfig).where(
            SimulationVariableConfig.unit_id == scope.unit_id,
            SimulationVariableConfig.is_latest.is_(True),
        )
    )
    max_x = limits.max_x if limits else 10
    max_y = limits.max_y if limits else 10
    if len(body.x_kpi_ids) > max_x:
        raise HTTPException(
            422, detail={"code": "max_x_exceeded", "limit": max_x}
        )
    if len(body.y_kpi_ids) > max_y:
        raise HTTPException(
            422, detail={"code": "max_y_exceeded", "limit": max_y}
        )
    requested = set(body.x_kpi_ids) | set(body.y_kpi_ids)
    known = set(
        db.scalars(
            select(KPIDefinition.id).where(
                KPIDefinition.library_scope_id == scope.id, KPIDefinition.id.in_(requested)
            )
        )
    )
    if known != requested:
        raise HTTPException(422, detail={"code": "kpi_outside_library_context"})
    canonical = {"x": sorted(body.x_kpi_ids), "y": sorted(body.y_kpi_ids)}
    return hashlib.sha256(str(canonical).encode()).hexdigest()


def scenario_definition_record(db: Session, item: ScenarioDefinition, definitions: dict[str, dict]):
    saved_map = db.get(KPIMap, item.kpi_map_version_id)
    current_map = db.scalar(
        select(KPIMap).where(
            KPIMap.map_id == saved_map.map_id,
            KPIMap.is_latest.is_(True),
            KPIMap.deleted_at.is_(None),
        )
    )
    return {
        "id": item.id,
        "scenario_id": item.scenario_id,
        "name": item.name,
        "description": item.description,
        "version": item.version,
        "created_by": item.created_by,
        "created_at": item.created_at,
        "edited_at": item.edited_at,
        "mapping": map_record(saved_map, definitions),
        "latest_mapping_version": current_map.version if current_map else None,
        "inconsistent": current_map is None or current_map.id != saved_map.id,
    }


@router.get("/kpi-maps")
def list_kpi_maps(
    site: str,
    process: str,
    plant: str,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    assert_unit(who.units, unit_id)
    scope = find_library_scope(db, unit_id, site, process, plant)
    if not scope:
        return {"items": []}
    maps = list(
        db.scalars(
            select(KPIMap)
            .where(
                KPIMap.library_scope_id == scope.id,
                KPIMap.is_latest.is_(True),
                KPIMap.deleted_at.is_(None),
            )
            .order_by(KPIMap.name)
        )
    )
    definitions = {
        k.id: kpi_record(k)
        for k in db.scalars(select(KPIDefinition).where(KPIDefinition.library_scope_id == scope.id))
    }
    return {
        "items": [
            map_record(item, definitions)
            for item in maps
        ]
    }


@router.get("/kpi-maps/{map_id}/versions")
def list_kpi_map_versions(
    map_id: str,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    versions = list(
        db.scalars(
            select(KPIMap)
            .where(KPIMap.map_id == map_id, KPIMap.deleted_at.is_(None))
            .order_by(KPIMap.version.desc())
        )
    )
    if not versions:
        raise HTTPException(404, "KPI map not found")
    scope = db.get(KPILibraryScope, versions[0].library_scope_id)
    assert_unit(who.units, scope.unit_id)
    definitions = {
        k.id: kpi_record(k)
        for k in db.scalars(select(KPIDefinition).where(KPIDefinition.library_scope_id == scope.id))
    }
    return {"items": [map_record(item, definitions) for item in versions]}


@router.post("/kpi-maps", status_code=201)
def create_kpi_map(
    body: KPIMapCreate,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    scope = find_library_scope(db, unit_id, body.site, body.process, body.plant)
    if not scope:
        raise HTTPException(422, detail={"code": "unknown_library_context"})
    content_hash = validate_map_body(db, scope, body)
    duplicate = db.scalar(
        select(KPIMap).where(
            KPIMap.library_scope_id == scope.id,
            KPIMap.is_latest.is_(True),
            KPIMap.deleted_at.is_(None),
            or_(KPIMap.name == body.name.strip(), KPIMap.content_hash == content_hash),
        )
    )
    if duplicate:
        code = "duplicate_map_name" if duplicate.name == body.name.strip() else "duplicate_map_content"
        raise HTTPException(409, detail={"code": code, "existing_id": duplicate.id})
    mapping = KPIMap(
        library_scope_id=scope.id,
        name=body.name.strip(),
        description=body.description.strip(),
        x_kpi_ids=body.x_kpi_ids,
        y_kpi_ids=body.y_kpi_ids,
        content_hash=content_hash,
        created_by=who.user_id,
    )
    db.add(mapping)
    db.commit()
    return {"id": mapping.id, "map_id": mapping.map_id, "version": mapping.version, "name": mapping.name}


@router.put("/kpi-maps/{map_id}", status_code=201)
def update_kpi_map(
    map_id: str,
    body: KPIMapCreate,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    current = db.scalar(
        select(KPIMap).where(
            KPIMap.map_id == map_id,
            KPIMap.is_latest.is_(True),
            KPIMap.deleted_at.is_(None),
        )
    )
    if not current:
        raise HTTPException(404, "KPI map not found")
    scope = find_library_scope(db, unit_id, body.site, body.process, body.plant)
    if not scope or scope.id != current.library_scope_id:
        raise HTTPException(422, detail={"code": "map_context_cannot_change"})
    content_hash = validate_map_body(db, scope, body)
    name = body.name.strip()
    if (
        current.name == name
        and current.description == body.description.strip()
        and current.content_hash == content_hash
    ):
        raise HTTPException(409, detail={"code": "no_map_changes"})
    duplicate = db.scalar(
        select(KPIMap).where(
            KPIMap.library_scope_id == scope.id,
            KPIMap.map_id != map_id,
            KPIMap.is_latest.is_(True),
            KPIMap.deleted_at.is_(None),
            or_(KPIMap.name == name, KPIMap.content_hash == content_hash),
        )
    )
    if duplicate:
        code = "duplicate_map_name" if duplicate.name == name else "duplicate_map_content"
        raise HTTPException(409, detail={"code": code, "existing_id": duplicate.map_id})
    current.is_latest = False
    version = KPIMap(
        map_id=map_id,
        library_scope_id=scope.id,
        version=current.version + 1,
        name=name,
        description=body.description.strip(),
        x_kpi_ids=body.x_kpi_ids,
        y_kpi_ids=body.y_kpi_ids,
        content_hash=content_hash,
        created_by=who.user_id,
        created_at=current.created_at,
        edited_at=datetime.now(timezone.utc),
    )
    db.add(version)
    db.commit()
    return {"id": version.id, "map_id": map_id, "version": version.version, "name": version.name}


@router.delete("/kpi-maps/{map_id}", status_code=204)
def delete_kpi_map(
    map_id: str,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    versions = list(db.scalars(select(KPIMap).where(KPIMap.map_id == map_id)))
    if not versions:
        raise HTTPException(404, "KPI map not found")
    scope = db.get(KPILibraryScope, versions[0].library_scope_id)
    assert_unit(who.units, scope.unit_id)
    deleted_at = datetime.now(timezone.utc)
    for version in versions:
        version.is_latest = False
        version.deleted_at = deleted_at
    db.commit()
    return Response(status_code=204)


@router.post("/kpis", status_code=201)
def create_kpi(
    body: KPICreate,
    unit_id: str = "HSM-2",
    set_version: int = 1,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    exists = db.scalar(
        select(KPIDefinition.id).where(
            KPIDefinition.unit_id == unit_id,
            KPIDefinition.set_version == set_version,
            KPIDefinition.kpi_id == body.code,
        )
    )
    if exists:
        raise HTTPException(409, detail={"code": "duplicate_kpi_code"})
    configured = set(
        db.execute(
            select(KPIConfigOption.kind, KPIConfigOption.value).where(
                KPIConfigOption.unit_id == unit_id
            )
        ).all()
    )
    requested = {
        ("category", body.category),
        ("data_type", body.data_type),
        ("unit", body.unit),
        ("site", body.site),
        ("process", body.process),
        ("plant", body.plant),
        ("workspace", db.info.get('workspace') or 'Production'),
    }
    if not requested <= configured:
        raise HTTPException(422, detail={"code": "unconfigured_kpi_option"})
    scope = db.scalar(
        select(KPILibraryScope).where(
            KPILibraryScope.unit_id == unit_id,
            KPILibraryScope.site == body.site,
            KPILibraryScope.process == body.process,
            KPILibraryScope.plant == body.plant,
        )
    )
    if not scope:
        scope = KPILibraryScope(
            unit_id=unit_id, site=body.site, process=body.process, plant=body.plant, workspace=db.info.get('workspace') or 'Production'
        )
        db.add(scope)
        db.flush()
    kpi = KPIDefinition(
        unit_id=unit_id,
        library_scope_id=scope.id,
        set_version=set_version,
        kpi_id=body.code,
        name=body.name,
        category=body.category,
        data_type=body.data_type,
        engineering_unit=body.unit,
        lower_bound=body.min_value,
        upper_bound=body.max_value,
        average_value=body.average_value,
        aggregation=body.aggregation,
        formula_dependencies=[],
    )
    db.add(kpi)
    db.commit()
    return kpi_record(kpi)


@router.patch("/kpis/{kpi_id}")
def update_kpi(
    kpi_id: str,
    body: KPIUpdate,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    kpi = db.get(KPIDefinition, kpi_id)
    if not kpi:
        raise HTTPException(404, "KPI not found")
    assert_unit(who.units, kpi.unit_id)
    values = body.model_dump(exclude_unset=True)
    mapping = {"unit": "engineering_unit", "min_value": "lower_bound", "max_value": "upper_bound"}
    for field, value in values.items():
        setattr(kpi, mapping.get(field, field), value)
    if kpi.lower_bound is not None and kpi.upper_bound is not None and kpi.upper_bound < kpi.lower_bound:
        raise HTTPException(422, detail={"code": "invalid_range"})
    db.commit()
    return kpi_record(kpi)


@router.get("/units/{unit_id}/kpis")
def get_kpis(
    unit_id: str,
    set_version: int = 1,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    assert_unit(who.units, unit_id)
    rows = catalogue(db, unit_id, set_version)
    latest = db.scalar(
        select(func.max(Observation.plant_date)).where(Observation.unit_id == unit_id)
    )
    return {
        "unit_id": unit_id,
        "set_version": set_version,
        "latest_complete_date": latest,
        "kpis": [
            {
                "kpi_id": k.kpi_id,
                "name": k.name,
                "category": k.category,
                "data_type": k.data_type,
                "unit": k.engineering_unit,
                "bounds": [k.lower_bound, k.upper_bound],
                "average_value": k.average_value,
                "aggregation": k.aggregation,
                "formula_dependencies": k.formula_dependencies,
            }
            for k in rows
        ],
    }


def add_plan(db: Session, revision: ScenarioRevision, plan):
    for kpi_id, days in plan.items():
        for day, raw in days.items():
            if isinstance(raw, dict):
                value, source = raw["value"], raw.get("source", "manual")
            else:
                value = raw.value if hasattr(raw, "value") else raw
                source = raw.source if hasattr(raw, "source") else "manual"
            db.add(
                PlanCell(
                    revision_id=revision.id,
                    kpi_id=kpi_id,
                    plant_date=day,
                    value=value,
                    source=source,
                )
            )


def check_plan_keys(plan, known: set[str], targets: list[str]):
    invalid = set(plan) - (known - set(targets))
    if invalid:
        raise HTTPException(
            422,
            detail={
                "code": "invalid_plan_kpi",
                "kpi_ids": sorted(invalid),
                "message": "plan rows must be known non-target KPIs",
            },
        )


def scenario_definition_inputs(
    db: Session, unit_id: str, body: ScenarioDefinitionCreate
) -> tuple[KPILibraryScope, KPIMap]:
    scope = find_library_scope(db, unit_id, body.site, body.process, body.plant)
    if not scope:
        raise HTTPException(422, detail={"code": "unknown_library_context"})
    mapping = db.get(KPIMap, body.kpi_map_version_id)
    if not mapping or mapping.library_scope_id != scope.id or mapping.deleted_at is not None:
        raise HTTPException(422, detail={"code": "mapping_outside_library_context"})
    return scope, mapping


@router.get("/scenario-definitions")
def list_scenario_definitions(
    site: str,
    process: str,
    plant: str,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    assert_unit(who.units, unit_id)
    scope = find_library_scope(db, unit_id, site, process, plant)
    if not scope:
        return {"items": []}
    rows = list(
        db.scalars(
            select(ScenarioDefinition)
            .where(
                ScenarioDefinition.library_scope_id == scope.id,
                ScenarioDefinition.is_latest.is_(True),
            )
            .order_by(ScenarioDefinition.name)
        )
    )
    definitions = {
        k.id: kpi_record(k)
        for k in db.scalars(select(KPIDefinition).where(KPIDefinition.library_scope_id == scope.id))
    }
    return {"items": [scenario_definition_record(db, row, definitions) for row in rows]}


def historical_dataset_record(item: HistoricalDataset):
    return {
        "id": item.id,
        "dataset_code": item.dataset_code,
        "scenario_definition_id": item.scenario_definition_id,
        "start_date": item.start_date,
        "end_date": item.end_date,
        "interval": item.interval,
        "description": item.description,
        "values": item.values,
        "row_count": len(item.values),
        "source": item.source,
        "created_by": item.created_by,
        "created_at": item.created_at,
        "edited_at": item.edited_at,
    }


def dataset_period_dates(start: date, end: date, interval: str) -> list[date]:
    dates: list[date] = []
    current = start
    step_months = {"month": 1, "quarter": 3, "year": 12}.get(interval)
    while current <= end:
        dates.append(current)
        if interval == "day":
            current += timedelta(days=1)
            continue
        month_index = current.month - 1 + step_months
        year = current.year + month_index // 12
        month = month_index % 12 + 1
        current = date(year, month, min(start.day, monthrange(year, month)[1]))
    return dates


@router.get("/historical-datasets")
def list_historical_datasets(
    scenario_definition_id: str,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    scenario = db.get(ScenarioDefinition, scenario_definition_id)
    if not scenario:
        raise HTTPException(404, "Scenario not found")
    scope = db.get(KPILibraryScope, scenario.library_scope_id)
    assert_unit(who.units, scope.unit_id)
    rows = list(
        db.scalars(
            select(HistoricalDataset)
            .where(HistoricalDataset.scenario_definition_id == scenario_definition_id)
            .order_by(HistoricalDataset.created_at.desc())
        )
    )
    return {"items": [historical_dataset_record(item) for item in rows]}


@router.get("/historical-datasets/{dataset_id}/eda/prophet")
def historical_prophet_eda(
    dataset_id: str,
    kpi_id: str,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    import json
    from .prophet_eda import analyze

    dataset = db.get(HistoricalDataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    scenario = db.get(ScenarioDefinition, dataset.scenario_definition_id)
    scope = db.get(KPILibraryScope, scenario.library_scope_id)
    assert_unit(who.units, scope.unit_id)
    mapping = db.get(KPIMap, scenario.kpi_map_version_id)
    if kpi_id not in mapping.x_kpi_ids + mapping.y_kpi_ids:
        raise HTTPException(422, "KPI is not mapped to this dataset")
    try:
        return analyze(json.dumps([[row.get('date'), row.get(kpi_id)] for row in dataset.values]))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "VizFlow AI analysis could not complete. Check the data and try again.") from exc


@router.post("/historical-datasets", status_code=201)
def create_historical_dataset(
    body: HistoricalDatasetCreate,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    scenario = db.get(ScenarioDefinition, body.scenario_definition_id)
    if not scenario or not scenario.is_latest:
        raise HTTPException(422, detail={"code": "invalid_scenario_version"})
    scope = db.get(KPILibraryScope, scenario.library_scope_id)
    assert_unit(who.units, scope.unit_id)
    mapping = db.get(KPIMap, scenario.kpi_map_version_id)
    allowed_ids = set(mapping.x_kpi_ids + mapping.y_kpi_ids)
    supplied_dates = [str(item["date"]) for item in body.values if "date" in item]
    if len(set(supplied_dates)) != len(body.values):
        raise HTTPException(422, detail={"code": "duplicate_or_missing_dates"})
    expected_dates = [item.isoformat() for item in dataset_period_dates(body.start_date, body.end_date, body.interval)]
    if supplied_dates != expected_dates:
        raise HTTPException(
            422,
            detail={
                "code": "interval_date_mismatch",
                "expected_rows": len(expected_dates),
                "actual_rows": len(supplied_dates),
            },
        )
    for row in body.values:
        try:
            row_date = datetime.strptime(str(row.get("date")), "%Y-%m-%d").date()
        except (TypeError, ValueError):
            raise HTTPException(422, detail={"code": "invalid_dataset_date"}) from None
        if row_date < body.start_date or row_date > body.end_date:
            raise HTTPException(422, detail={"code": "dataset_date_out_of_range"})
        invalid = set(row) - allowed_ids - {"date"}
        if invalid:
            raise HTTPException(422, detail={"code": "invalid_dataset_kpi", "kpi_ids": sorted(invalid)})
        for key in allowed_ids:
            value = row.get(key)
            if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
                raise HTTPException(422, detail={"code": "incomplete_dataset", "kpi_id": key})
    prefix = datetime.now(timezone.utc).strftime("HIST-%Y%m%d")
    count = db.scalar(select(func.count()).select_from(HistoricalDataset).where(HistoricalDataset.dataset_code.like(f"{prefix}-%"))) or 0
    code = f"{prefix}-{count + 1:04d}"
    while db.scalar(select(HistoricalDataset.id).where(HistoricalDataset.dataset_code == code)):
        count += 1
        code = f"{prefix}-{count + 1:04d}"
    item = HistoricalDataset(
        dataset_code=code,
        scenario_definition_id=scenario.id,
        start_date=body.start_date,
        end_date=body.end_date,
        interval=body.interval,
        description=body.description,
        values=body.values,
        source=body.source,
        created_by=who.user_id,
    )
    db.add(item)
    db.commit()
    return historical_dataset_record(item)


def simulation_dataset_record(db: Session, dataset: HistoricalDataset):
    record = historical_dataset_record(dataset)
    scenario = db.get(ScenarioDefinition, dataset.scenario_definition_id)
    mapping = db.get(KPIMap, scenario.kpi_map_version_id)
    definitions = {item.id: kpi_record(item) for item in db.scalars(select(KPIDefinition).where(KPIDefinition.library_scope_id == scenario.library_scope_id))}
    record["scenario"] = {"id": scenario.id, "name": scenario.name, "description": scenario.description, "version": scenario.version}
    record["mapping"] = map_record(mapping, definitions)
    return record


def simulation_group_record(db: Session, group: SimulationGroup):
    simulations = list(
        db.scalars(
            select(SimulationDefinition)
            .where(SimulationDefinition.simulation_group_id == group.id)
            .order_by(SimulationDefinition.position, SimulationDefinition.created_at)
        )
    )
    items = []
    for simulation in simulations:
        dataset = db.get(HistoricalDataset, simulation.historical_dataset_id)
        items.append({
            "id": simulation.id,
            "name": simulation.name,
            "description": simulation.description,
            "position": simulation.position,
            "configuration": simulation.configuration or {},
            "is_archived": simulation.is_archived,
            "dataset": simulation_dataset_record(db, dataset),
            "created_at": simulation.created_at,
            "edited_at": simulation.edited_at,
        })
    return {
        "id": group.id,
        "name": group.name,
        "description": group.description,
        "created_by": group.created_by,
        "created_at": group.created_at,
        "edited_at": group.edited_at,
        "simulations": items,
    }


@router.get("/simulations")
def list_simulations(db: Session = Depends(get_db), who: Principal = Depends(principal)):
    items = []
    for group in db.scalars(select(SimulationGroup).order_by(SimulationGroup.name)):
        scope = db.get(KPILibraryScope, group.library_scope_id)
        if "*" not in who.units and scope.unit_id not in who.units:
            continue
        for simulation in simulation_group_record(db, group)["simulations"]:
            items.append({**simulation, "group_name": group.name, "group_description": group.description,
                          "workspace":scope.workspace, "site": scope.site, "process": scope.process, "plant": scope.plant,
                          "input_runs": [simulation_input_run_record(run) for run in db.scalars(select(SimulationInputRun).where(SimulationInputRun.simulation_id == simulation["id"]).order_by(SimulationInputRun.created_at.desc()))]})
    return {"items": items}


@router.get("/simulation-groups")
def list_simulation_groups(site: str, process: str, plant: str, unit_id: str = "HSM-2", db: Session = Depends(get_db), who: Principal = Depends(principal)):
    assert_unit(who.units, unit_id)
    scope = find_library_scope(db, unit_id, site, process, plant)
    if not scope:
        return {"groups": [], "datasets": []}
    groups = list(db.scalars(select(SimulationGroup).where(SimulationGroup.library_scope_id == scope.id).order_by(SimulationGroup.created_at.desc())))
    scenario_ids = list(db.scalars(select(ScenarioDefinition.id).where(ScenarioDefinition.library_scope_id == scope.id)))
    datasets = list(db.scalars(select(HistoricalDataset).where(HistoricalDataset.scenario_definition_id.in_(scenario_ids)).order_by(HistoricalDataset.created_at.desc()))) if scenario_ids else []
    return {"groups": [simulation_group_record(db, item) for item in groups], "datasets": [simulation_dataset_record(db, item) for item in datasets]}


@router.post("/simulation-groups", status_code=201)
def create_simulation_group(body: SimulationGroupCreate, unit_id: str = "HSM-2", db: Session = Depends(get_db), who: Principal = Depends(principal)):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    scope = find_library_scope(db, unit_id, body.site, body.process, body.plant)
    if not scope:
        raise HTTPException(422, detail={"code": "unknown_library_context"})
    duplicate = db.scalar(select(SimulationGroup.id).where(SimulationGroup.library_scope_id == scope.id, func.lower(SimulationGroup.name) == body.name.strip().lower()))
    if duplicate:
        raise HTTPException(409, detail={"code": "duplicate_simulation_group"})
    group = SimulationGroup(library_scope_id=scope.id, name=body.name.strip(), description=body.description.strip(), created_by=who.user_id)
    db.add(group)
    db.commit()
    return simulation_group_record(db, group)


def simulation_input_context(db: Session, simulation_id: str, who: Principal):
    simulation = db.get(SimulationDefinition, simulation_id)
    if not simulation:
        raise HTTPException(404, "Simulation not found")
    group = db.get(SimulationGroup, simulation.simulation_group_id)
    scope = db.get(KPILibraryScope, group.library_scope_id)
    assert_unit(who.units, scope.unit_id)
    dataset = db.get(HistoricalDataset, simulation.historical_dataset_id)
    scenario = db.get(ScenarioDefinition, dataset.scenario_definition_id)
    mapping = db.get(KPIMap, scenario.kpi_map_version_id)
    periods = (simulation.configuration or {}).get("number_of_periods")
    if not isinstance(periods, int) or periods < 1:
        raise HTTPException(422, detail={"code": "configure_periods_first"})
    last = max(date.fromisoformat(str(row["date"])) for row in dataset.values)
    dates = []
    for index in range(1, periods + 1):
        if dataset.interval == "day":
            current = last + timedelta(days=index)
        else:
            step = {"month": 1, "quarter": 3, "year": 12}[dataset.interval]
            month_index = last.month - 1 + step * index
            year, month = last.year + month_index // 12, month_index % 12 + 1
            current = date(year, month, min(last.day, monthrange(year, month)[1]))
        dates.append(current.isoformat())
    kpis = [kpi_record(db.get(KPIDefinition, key)) for key in mapping.x_kpi_ids]
    for kpi in kpis:
        historical_values = [row[kpi["id"]] for row in dataset.values
                             if isinstance(row.get(kpi["id"]), (int, float))
                             and not isinstance(row.get(kpi["id"]), bool)
                             and math.isfinite(row[kpi["id"]])]
        kpi["historical_min"] = min(historical_values) if historical_values else None
        kpi["historical_max"] = max(historical_values) if historical_values else None
        kpi["historical_values"] = historical_values
    return simulation, dataset, dates, kpis


def simulation_input_run_record(item: SimulationInputRun):
    return {"id": item.id, "run_code": item.run_code, "name": item.name, "description": item.description, "simulation_id": item.simulation_id,
            "historical_dataset_id": item.historical_dataset_id, "interval": item.interval,
            "number_of_periods": item.number_of_periods, "values": item.values,
            "created_at": item.created_at, "created_by": item.created_by}


@router.get("/simulations/{simulation_id}/input-runs")
def list_simulation_input_runs(simulation_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    simulation, dataset, dates, kpis = simulation_input_context(db, simulation_id, who)
    rows = db.scalars(select(SimulationInputRun).where(SimulationInputRun.simulation_id == simulation.id).order_by(SimulationInputRun.created_at.desc()))
    return {"dates": dates, "x_kpis": kpis, "interval": dataset.interval,
            "items": [simulation_input_run_record(item) for item in rows]}


@router.post('/simulations/{simulation_id}/predictor-series')
def generate_predictor_series(simulation_id: str, body: PredictorSeriesOptions, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    from .forecasting.predictor_series import forecast_predictor
    from .forecasting.simulation_prediction import inference_lock
    from .forecasting.timesfm3_mlx import simulation_timesfm_provider
    simulation, dataset, dates, kpis = simulation_input_context(db, simulation_id, who)
    if simulation.is_archived:
        raise HTTPException(409, 'Archived simulations cannot generate predictor inputs.')
    if body.kpi_id not in {k['id'] for k in kpis}:
        raise HTTPException(422, 'Select a predictor from this simulation’s KPI mapping.')
    if body.dates != dates:
        raise HTTPException(409, 'The simulation periods have changed. Reload the input grid.')
    if not inference_lock.acquire(blocking=False):
        raise HTTPException(409, 'VizFlow AI is processing another prediction. Try again shortly.')
    try:
        try:
            values = forecast_predictor(simulation_timesfm_provider(), dataset, body.kpi_id, dates)
            return {'dates': dates, 'values': values}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(503, 'VizFlow AI time-series prediction is unavailable. Check model setup and try again.') from exc
    finally:
        inference_lock.release()


@router.post("/simulations/{simulation_id}/input-runs", status_code=201)
def create_simulation_input_run(simulation_id: str, body: SimulationInputRunCreate, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    who.require("planner", "admin")
    simulation, dataset, dates, kpis = simulation_input_context(db, simulation_id, who)
    keys = {kpi["id"] for kpi in kpis}
    if simulation.is_archived:
        raise HTTPException(409, detail={"code": "simulation_archived"})
    if [row.get("date") for row in body.values] != dates:
        raise HTTPException(422, detail={"code": "run_dates_changed", "message": "Configuration changed. Reopen the run grid."})
    for row in body.values:
        if set(row) != keys | {"date"} or any(isinstance(row[key], bool) or not isinstance(row[key], (int, float)) or not math.isfinite(row[key]) for key in keys):
            raise HTTPException(422, detail={"code": "invalid_predictor_values"})
    item = SimulationInputRun(run_code=f"SIMRUN-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:12].upper()}",
                              description=body.description,
                              name=body.name.strip(),
                              simulation_id=simulation.id, historical_dataset_id=dataset.id,
                              interval=dataset.interval, number_of_periods=len(dates), values=body.values, created_by=who.user_id)
    db.add(item)
    db.commit()
    return simulation_input_run_record(item)


def prediction_context(db, simulation_id, run_id, who):
    simulation = db.get(SimulationDefinition, simulation_id)
    run = db.get(SimulationInputRun, run_id)
    if not simulation or not run or run.simulation_id != simulation_id:
        raise HTTPException(404, "Simulation run not found")
    group = db.get(SimulationGroup, simulation.simulation_group_id)
    scope = db.get(KPILibraryScope, group.library_scope_id)
    assert_unit(who.units, scope.unit_id)
    dataset = db.get(HistoricalDataset, run.historical_dataset_id)
    scenario = db.get(ScenarioDefinition, dataset.scenario_definition_id)
    if scenario.library_scope_id != group.library_scope_id:
        raise HTTPException(422, "Dataset library context does not match the simulation")
    mapping = db.get(KPIMap, scenario.kpi_map_version_id)
    return simulation, run, dataset, mapping


def prediction_record(item):
    if not item:
        return {"status": "pending", "values": []}
    return {"id": item.id, "prediction_code": item.prediction_code, "status": "complete", "input_run_id": item.input_run_id,
            "values": item.values, "manifest": item.manifest,
            "created_at": item.created_at.replace(tzinfo=timezone.utc) if item.created_at.tzinfo is None else item.created_at,
            "created_by": item.created_by}


@router.get("/simulations/{simulation_id}/input-runs/{run_id}/prediction")
def get_input_prediction(simulation_id: str, run_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    prediction_context(db, simulation_id, run_id, who)
    return prediction_record(db.scalar(select(SimulationRunPrediction).where(SimulationRunPrediction.input_run_id == run_id).order_by(SimulationRunPrediction.created_at.desc(), SimulationRunPrediction.id.desc())))


@router.get("/simulations/{simulation_id}/input-runs/{run_id}/predictions")
def list_input_predictions(simulation_id: str, run_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    prediction_context(db, simulation_id, run_id, who)
    items = db.scalars(select(SimulationRunPrediction).where(SimulationRunPrediction.input_run_id == run_id).order_by(SimulationRunPrediction.created_at.desc(), SimulationRunPrediction.id.desc()))
    return {"items": [{key: value for key, value in prediction_record(item).items() if key != 'values'} for item in items]}


@router.get("/simulations/{simulation_id}/input-runs/{run_id}/predictions/{prediction_id}")
def get_saved_input_prediction(simulation_id: str, run_id: str, prediction_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    prediction_context(db, simulation_id, run_id, who)
    item = db.get(SimulationRunPrediction, prediction_id)
    if not item or item.input_run_id != run_id:
        raise HTTPException(404, 'Prediction run not found')
    return prediction_record(item)


@router.get("/simulations/{simulation_id}/input-runs/{run_id}/predictions/{prediction_id}/report")
def download_prediction_report(simulation_id: str, run_id: str, prediction_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    from .management_report import build_management_report

    simulation, run, dataset, mapping = prediction_context(db, simulation_id, run_id, who)
    prediction = db.get(SimulationRunPrediction, prediction_id)
    if not prediction or prediction.input_run_id != run_id:
        raise HTTPException(404, 'Prediction run not found')
    scenario = db.get(ScenarioDefinition, dataset.scenario_definition_id)
    group = db.get(SimulationGroup, simulation.simulation_group_id)
    scope = db.get(KPILibraryScope, group.library_scope_id)
    def record(item, keys):
        return {key: getattr(item, key) for key in keys.split()}
    def kpi(key):
        item = db.get(KPIDefinition, key)
        return {'id': item.id, 'name': item.name, 'unit': item.engineering_unit,
                'min': item.lower_bound, 'max': item.upper_bound}
    context = {
        'simulation': record(simulation, 'id name description created_by created_at'),
        'run': record(run, 'run_code name description values interval created_by created_at'),
        'dataset': record(dataset, 'dataset_code description values'),
        'scenario': record(scenario, 'name description version'),
        'mapping': record(mapping, 'id name description version'),
        'group': record(group, 'name description'),
        'prediction': record(prediction, 'id prediction_code values manifest created_by created_at'),
        'scope': f'{scope.site} / {scope.process} / {scope.plant}',
        'x': [kpi(key) for key in mapping.x_kpi_ids], 'y': [kpi(key) for key in mapping.y_kpi_ids],
    }
    from .report_storage import saved_report
    database_key = db.get_bind().url.render_as_string(hide_password=True)
    pdf = saved_report(database_key, prediction.id, lambda: build_management_report(context))
    return Response(pdf, media_type='application/pdf', headers={
        'Content-Disposition': f'attachment; filename="{prediction.prediction_code}-management-report.pdf"',
        'Cache-Control': 'private, no-store',
        'X-Content-Type-Options': 'nosniff',
    })


@router.post("/simulations/{simulation_id}/input-runs/{run_id}/prediction")
@router.post("/simulations/{simulation_id}/input-runs/{run_id}/predictions")
def predict_input_run(simulation_id: str, run_id: str, body: PredictionOptions | None = None, request_key: str | None = Header(default=None, alias="Idempotency-Key", min_length=1, max_length=100), db: Session = Depends(get_db), who: Principal = Depends(principal)):
    from .forecasting.base import ProviderError
    from .forecasting.simulation_prediction import inference_lock, predict_saved_run
    from .forecasting.timesfm3_mlx import simulation_timesfm_provider
    from sqlalchemy.exc import IntegrityError

    simulation, run, dataset, mapping = prediction_context(db, simulation_id, run_id, who)
    parameters = (body.parameters if body else ModelParameters()).model_dump()
    existing = db.scalar(select(SimulationRunPrediction).where(SimulationRunPrediction.input_run_id == run_id, SimulationRunPrediction.request_key == request_key)) if request_key else None
    if existing:
        if existing.manifest.get('parameters', ModelParameters().model_dump()) != parameters:
            raise HTTPException(409, 'This prediction request already used different model parameters. Start a new prediction.')
        return prediction_record(existing)
    if simulation.is_archived:
        raise HTTPException(409, "Archived simulations cannot run new predictions")
    if not inference_lock.acquire(blocking=False):
        raise HTTPException(409, "VizFlow AI is processing another prediction. Please try again shortly.")
    try:
        try:
            values, manifest = predict_saved_run(simulation_timesfm_provider(), dataset, run, mapping, parameters)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except ProviderError as exc:
            raise HTTPException(503, "VizFlow AI prediction is unavailable. Check the model configuration and try again. No predicted values were saved.") from exc
        except Exception as exc:
            raise HTTPException(503, "VizFlow AI prediction failed. Check model setup and try again. No predicted values were saved.") from exc
        item = SimulationRunPrediction(input_run_id=run.id, prediction_code=f"PRED-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:12].upper()}", request_key=request_key, values=values, manifest=manifest, created_by=who.user_id)
        db.add(item)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            item = db.scalar(select(SimulationRunPrediction).where(SimulationRunPrediction.input_run_id == run_id, SimulationRunPrediction.request_key == request_key)) if request_key else None
            if not item:
                raise HTTPException(409, "The run changed during prediction. Please reload.") from None
            if item.manifest.get('parameters', ModelParameters().model_dump()) != parameters:
                raise HTTPException(409, 'This prediction request already used different model parameters. Start a new prediction.')
        return prediction_record(item)
    finally:
        inference_lock.release()


@router.post('/simulations/{simulation_id}/input-runs/{run_id}/segment-analysis')
def segment_analysis(simulation_id: str, run_id: str, body: SegmentOptions, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    from .forecasting.segment_analysis import rolling_validation
    from .forecasting.simulation_prediction import inference_lock
    from .forecasting.timesfm3_mlx import simulation_timesfm_provider
    simulation, run, dataset, mapping = prediction_context(db, simulation_id, run_id, who)
    if simulation.is_archived:
        raise HTTPException(409, 'Archived simulations cannot run segment analysis.')
    if not inference_lock.acquire(blocking=False):
        raise HTTPException(409, 'VizFlow AI is processing another prediction. Try again shortly.')
    try:
        try:
            return rolling_validation(simulation_timesfm_provider(), dataset, mapping, body)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(503, 'VizFlow AI segment analysis is unavailable. Check model setup and try again.') from exc
    finally:
        inference_lock.release()


@router.post('/simulations/{simulation_id}/input-runs/{run_id}/validation')
def range_validation(simulation_id: str, run_id: str, body: ValidationOptions, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    from .forecasting.segment_analysis import selected_validation
    from .forecasting.simulation_prediction import inference_lock
    from .forecasting.timesfm3_mlx import simulation_timesfm_provider
    simulation, run, dataset, mapping = prediction_context(db, simulation_id, run_id, who)
    if simulation.is_archived:
        raise HTTPException(409, 'Archived simulations cannot run validation.')
    if not inference_lock.acquire(blocking=False):
        raise HTTPException(409, 'VizFlow AI is processing another prediction. Try again shortly.')
    try:
        try:
            return selected_validation(simulation_timesfm_provider(), dataset, mapping, body)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(503, 'VizFlow AI validation is unavailable. Check model setup and try again.') from exc
    finally:
        inference_lock.release()


@router.put("/simulations/{simulation_id}/configuration")
def update_simulation_configuration(simulation_id: str, body: SimulationConfigurationUpdate, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    who.require("planner", "admin")
    simulation = db.get(SimulationDefinition, simulation_id)
    if not simulation:
        raise HTTPException(404, "Simulation not found")
    group = db.get(SimulationGroup, simulation.simulation_group_id)
    scope = db.get(KPILibraryScope, group.library_scope_id)
    assert_unit(who.units, scope.unit_id)
    if simulation.is_archived:
        raise HTTPException(409, detail={"code": "simulation_archived"})
    simulation.configuration = {**(simulation.configuration or {}), **body.model_dump()}
    db.commit()
    return {"configuration": simulation.configuration}


@router.post("/simulations/{simulation_id}/archive", status_code=200)
def archive_simulation(simulation_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    who.require("planner", "admin")
    simulation = db.get(SimulationDefinition, simulation_id)
    if not simulation:
        raise HTTPException(404, "Simulation not found")
    group = db.get(SimulationGroup, simulation.simulation_group_id)
    scope = db.get(KPILibraryScope, group.library_scope_id)
    assert_unit(who.units, scope.unit_id)
    simulation.is_archived = True
    db.commit()
    return {"id": simulation.id, "is_archived": True}


@router.post("/simulations", status_code=201)
def create_simulation(body: SimulationDefinitionCreate, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    who.require("planner", "admin")
    group = db.get(SimulationGroup, body.simulation_group_id)
    dataset = db.get(HistoricalDataset, body.historical_dataset_id)
    if not group or not dataset:
        raise HTTPException(404, "Simulation group or dataset not found")
    scenario = db.get(ScenarioDefinition, dataset.scenario_definition_id)
    if not scenario or scenario.library_scope_id != group.library_scope_id:
        raise HTTPException(422, detail={"code": "dataset_outside_library_context"})
    duplicate = db.scalar(select(SimulationDefinition.id).where(SimulationDefinition.simulation_group_id == group.id, func.lower(SimulationDefinition.name) == body.name.strip().lower()))
    if duplicate:
        raise HTTPException(409, detail={"code": "duplicate_simulation_name"})
    position = db.scalar(select(func.count()).select_from(SimulationDefinition).where(SimulationDefinition.simulation_group_id == group.id)) or 0
    simulation = SimulationDefinition(simulation_group_id=group.id, historical_dataset_id=dataset.id, name=body.name.strip(), description=body.description.strip(), position=position, created_by=who.user_id)
    db.add(simulation)
    db.commit()
    return simulation_group_record(db, group)


@router.post("/scenario-definitions", status_code=201)
def create_scenario_definition(
    body: ScenarioDefinitionCreate,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    scope, mapping = scenario_definition_inputs(db, unit_id, body)
    name = body.name.strip()
    duplicate = db.scalar(
        select(ScenarioDefinition.id).where(
            ScenarioDefinition.library_scope_id == scope.id,
            ScenarioDefinition.is_latest.is_(True),
            func.lower(ScenarioDefinition.name) == name.lower(),
        )
    )
    if duplicate:
        raise HTTPException(409, detail={"code": "duplicate_scenario_name"})
    item = ScenarioDefinition(
        library_scope_id=scope.id,
        kpi_map_version_id=mapping.id,
        name=name,
        description=body.description.strip(),
        created_by=who.user_id,
    )
    db.add(item)
    db.commit()
    return {"id": item.id, "scenario_id": item.scenario_id, "version": item.version, "name": item.name}


@router.put("/scenario-definitions/{scenario_id}", status_code=201)
def update_scenario_definition(
    scenario_id: str,
    body: ScenarioDefinitionCreate,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    assert_unit(who.units, unit_id)
    current = db.scalar(
        select(ScenarioDefinition).where(
            ScenarioDefinition.scenario_id == scenario_id,
            ScenarioDefinition.is_latest.is_(True),
        )
    )
    if not current:
        raise HTTPException(404, "Scenario not found")
    scope, mapping = scenario_definition_inputs(db, unit_id, body)
    if scope.id != current.library_scope_id:
        raise HTTPException(422, detail={"code": "scenario_context_cannot_change"})
    name = body.name.strip()
    if (
        current.name == name
        and current.description == body.description.strip()
        and current.kpi_map_version_id == mapping.id
    ):
        raise HTTPException(409, detail={"code": "no_scenario_changes"})
    duplicate = db.scalar(
        select(ScenarioDefinition.id).where(
            ScenarioDefinition.library_scope_id == scope.id,
            ScenarioDefinition.scenario_id != scenario_id,
            ScenarioDefinition.is_latest.is_(True),
            func.lower(ScenarioDefinition.name) == name.lower(),
        )
    )
    if duplicate:
        raise HTTPException(409, detail={"code": "duplicate_scenario_name"})
    current.is_latest = False
    item = ScenarioDefinition(
        scenario_id=scenario_id,
        library_scope_id=scope.id,
        kpi_map_version_id=mapping.id,
        name=name,
        description=body.description.strip(),
        version=current.version + 1,
        created_by=who.user_id,
        created_at=current.created_at,
        edited_at=datetime.now(timezone.utc),
    )
    db.add(item)
    db.commit()
    return {"id": item.id, "scenario_id": item.scenario_id, "version": item.version, "name": item.name}


@router.post("/scenarios", status_code=201)
def create_scenario(
    body: ScenarioCreate, db: Session = Depends(get_db), who: Principal = Depends(principal)
):
    who.require("planner", "admin")
    assert_unit(who.units, body.unit_id)
    scope = find_library_scope(db, body.unit_id, body.site, body.process, body.plant)
    if not scope:
        raise HTTPException(422, detail={"code": "unknown_library_context"})
    duplicate = db.scalar(
        select(ScenarioRevision.id).where(
            ScenarioRevision.library_scope_id == scope.id,
            ScenarioRevision.parent_revision_id.is_(None),
            func.lower(ScenarioRevision.name) == body.name.strip().lower(),
        )
    )
    if duplicate:
        raise HTTPException(409, detail={"code": "duplicate_scenario_name"})
    known = set(
        db.scalars(
            select(KPIDefinition.kpi_id).where(
                KPIDefinition.library_scope_id == scope.id,
                KPIDefinition.set_version == body.set_version,
            )
        )
    )
    if not set(body.targets) <= known:
        raise HTTPException(422, detail={"code": "unknown_target"})
    check_plan_keys(body.plan, known, body.targets)
    snap = create_snapshot(db, body.unit_id, body.set_version, body.cutoff, body.history_days)
    revision = ScenarioRevision(
        name=body.name.strip(),
        library_scope_id=scope.id,
        snapshot_id=snap.id,
        ordered_targets=body.targets,
        horizon_days=body.horizon_days,
        author=who.user_id,
    )
    db.add(revision)
    db.flush()
    add_plan(db, revision, body.plan)
    db.commit()
    return {"scenario_id": revision.id, "revision_id": revision.id, **validate_revision(db, revision)}


@router.get("/scenarios")
def list_scenarios(
    site: str,
    process: str,
    plant: str,
    unit_id: str = "HSM-2",
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    assert_unit(who.units, unit_id)
    scope = find_library_scope(db, unit_id, site, process, plant)
    if not scope:
        return {"items": []}
    rows = list(
        db.scalars(
            select(ScenarioRevision)
            .where(
                ScenarioRevision.library_scope_id == scope.id,
                ScenarioRevision.parent_revision_id.is_(None),
            )
            .order_by(ScenarioRevision.created_at.desc())
        )
    )
    return {
        "items": [
            {
                "id": row.id,
                "name": row.name,
                "site": scope.site,
                "process": scope.process,
                "plant": scope.plant,
                "horizon_days": row.horizon_days,
                "targets": row.ordered_targets,
                "created_at": row.created_at,
            }
            for row in rows
        ]
    }


@router.post("/scenarios/{scenario_id}/revisions", status_code=201)
def create_revision(
    scenario_id: str,
    body: RevisionCreate,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    parent, snap = revision_scope(db, body.parent_revision_id, who)
    if scenario_id != parent.id:
        raise HTTPException(409, detail={"code": "stale_parent"})
    targets = body.targets or parent.ordered_targets
    if len(targets) != 3 or len(set(targets)) != 3:
        raise HTTPException(422, detail={"code": "target_count"})
    horizon = body.horizon_days or parent.horizon_days
    known = {k.kpi_id for k in catalogue(db, snap.unit_id, snap.set_version)}
    check_plan_keys(body.plan, known, targets)
    revision = ScenarioRevision(
        parent_revision_id=parent.id,
        library_scope_id=parent.library_scope_id,
        name=body.name or parent.name,
        snapshot_id=snap.id,
        ordered_targets=targets,
        horizon_days=horizon,
        author=who.user_id,
        version=parent.version + 1,
        warning_acknowledgement=body.warning_acknowledgement,
    )
    db.add(revision)
    db.flush()
    merged = {}
    if targets == parent.ordered_targets and horizon == parent.horizon_days:
        for cell in db.scalars(select(PlanCell).where(PlanCell.revision_id == parent.id)):
            merged.setdefault(cell.kpi_id, {})[cell.plant_date] = {
                "value": cell.value,
                "source": cell.source,
            }
    for kpi_id, days in body.plan.items():
        for day, value in days.items():
            merged.setdefault(kpi_id, {})[day] = value
    add_plan(db, revision, merged)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(422, detail={"code": "duplicate_plan_cell"})
    return {"revision_id": revision.id, **validate_revision(db, revision)}


@router.get("/revisions/{revision_id}")
def get_revision(
    revision_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)
):
    revision, snap = revision_scope(db, revision_id, who)
    cells = list(db.scalars(select(PlanCell).where(PlanCell.revision_id == revision.id)))
    return {
        "id": revision.id,
        "name": revision.name,
        "unit_id": snap.unit_id,
        "snapshot_id": snap.id,
        "cutoff": snap.cutoff,
        "targets": revision.ordered_targets,
        "horizon_days": revision.horizon_days,
        "plan": [
            {"kpi_id": c.kpi_id, "date": c.plant_date, "value": c.value, "source": c.source}
            for c in cells
        ],
        "validation": validate_revision(db, revision),
    }


@router.post("/revisions/{revision_id}/validate")
def validate(revision_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    revision, _ = revision_scope(db, revision_id, who)
    return validate_revision(db, revision)


def template_bytes(db, revision, snap):
    validation = validate_revision(db, revision)
    definitions = {k.kpi_id: k for k in catalogue(db, snap.unit_id, snap.set_version)}
    cells = {
        (c.kpi_id, c.plant_date): c.value
        for c in db.scalars(select(PlanCell).where(PlanCell.revision_id == revision.id))
    }
    dates = [snap.cutoff + timedelta(days=i) for i in range(1, revision.horizon_days + 1)]
    wb = Workbook()
    ws = wb.active
    ws.title = "Plan"
    ws.append(["kpi_id", "unit", *[d.isoformat() for d in dates]])
    for kpi in validation["inputs"]:
        ws.append([kpi, definitions[kpi].engineering_unit, *[cells.get((kpi, d)) for d in dates]])
    ws.freeze_panes = "C2"
    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


@router.get("/revisions/{revision_id}/template")
def template(revision_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    revision, snap = revision_scope(db, revision_id, who)
    return Response(
        template_bytes(db, revision, snap),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="plan-{revision.id}.xlsx"'},
    )


@router.post("/revisions/{revision_id}/preview")
async def preview(
    revision_id: str,
    file: UploadFile,
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    revision, snap = revision_scope(db, revision_id, who)
    try:
        wb = load_workbook(io.BytesIO(await file.read()), data_only=False)
    except Exception as exc:
        raise HTTPException(422, detail={"code": "invalid_workbook", "message": str(exc)})
    ws = wb["Plan"] if "Plan" in wb.sheetnames else wb.active
    headers = [cell.value for cell in ws[1]]
    errors, changes = [], []
    if len(headers) != len(set(headers)):
        errors.append({"code": "duplicate_header"})
    definitions = {k.kpi_id: k for k in catalogue(db, snap.unit_id, snap.set_version)}
    allowed = set(validate_revision(db, revision)["inputs"])
    for row in ws.iter_rows(min_row=2):
        kpi, unit = row[0].value, row[1].value
        if kpi not in allowed:
            errors.append({"code": "invalid_kpi", "kpi_id": kpi})
            continue
        if unit != definitions[kpi].engineering_unit:
            errors.append({"code": "invalid_unit", "kpi_id": kpi})
            continue
        for column, cell in enumerate(row[2:], start=2):
            if cell.data_type == "f":
                errors.append({"code": "formula", "kpi_id": kpi, "date": headers[column]})
            elif cell.value is not None:
                changes.append({"kpi_id": kpi, "date": headers[column], "value": cell.value})
    return {"valid": not errors, "errors": errors, "changes": changes}


@router.post("/runs", status_code=202)
def create_run(
    body: RunCreate,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    who: Principal = Depends(principal),
):
    who.require("planner", "admin")
    revision, _ = revision_scope(db, body.revision_id, who)
    validation = validate_revision(db, revision)
    if not validation["valid"]:
        raise HTTPException(422, detail=validation)
    warning_ids = {w["id"] for w in validation["warnings"]}
    if not warning_ids <= set(body.acknowledged_warning_ids):
        raise HTTPException(
            422, detail={"code": "warnings_not_acknowledged", "warning_ids": sorted(warning_ids)}
        )
    request_hash = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    existing = db.scalar(
        select(Run).where(Run.caller == who.user_id, Run.idempotency_key == idempotency_key)
    )
    if existing:
        if existing.request_hash != request_hash:
            raise HTTPException(409, detail={"code": "idempotency_conflict"})
        return {"run_id": existing.id, "status": existing.status}
    run = Run(
        revision_id=revision.id,
        caller=who.user_id,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        provider=body.provider,
        provider_manifest={"settings": body.settings},
    )
    db.add(run)
    db.commit()
    return {"run_id": run.id, "status": run.status}


def run_scope(db, run_id, who):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(404, "run not found")
    revision, snap = revision_scope(db, run.revision_id, who)
    return run, revision, snap


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    run, _, _ = run_scope(db, run_id, who)
    return {
        "id": run.id,
        "status": run.status,
        "provider": run.provider,
        "stage": "forecasting" if run.status == RunStatus.running else run.status,
        "error_code": run.error_code,
        "error_detail": run.error_detail,
    }


@router.get("/runs/{run_id}/results")
def results(run_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    run, revision, snap = run_scope(db, run_id, who)
    if run.status != RunStatus.completed:
        raise HTTPException(409, detail={"code": "results_not_ready", "status": run.status})
    rows = list(
        db.scalars(
            select(Forecast)
            .where(Forecast.run_id == run.id)
            .order_by(Forecast.target_id, Forecast.plant_date)
        )
    )
    return {
        "run_id": run.id,
        "provider": run.provider,
        "manifest": run.provider_manifest,
        "snapshot": {"id": snap.id, "cutoff": snap.cutoff, "as_of": snap.as_of},
        "targets": revision.ordered_targets,
        "records": [
            {
                "target_id": r.target_id,
                "date": r.plant_date,
                "point": r.point,
                "quantiles": r.quantiles,
            }
            for r in rows
        ],
    }


@router.get("/compare")
def compare(
    base: str, candidate: str, db: Session = Depends(get_db), who: Principal = Depends(principal)
):
    a, ar, asnap = run_scope(db, base, who)
    b, br, bsnap = run_scope(db, candidate, who)
    if a.status != RunStatus.completed or b.status != RunStatus.completed:
        raise HTTPException(409, detail={"code": "run_incomplete"})
    if (
        asnap.id != bsnap.id
        or ar.ordered_targets != br.ordered_targets
        or ar.horizon_days != br.horizon_days
    ):
        raise HTTPException(409, detail={"code": "incompatible_runs"})
    aa = {
        (r.target_id, r.plant_date): r
        for r in db.scalars(select(Forecast).where(Forecast.run_id == a.id))
    }
    bb = {
        (r.target_id, r.plant_date): r
        for r in db.scalars(select(Forecast).where(Forecast.run_id == b.id))
    }
    return {
        "base": base,
        "candidate": candidate,
        "deltas": [
            {
                "target_id": key[0],
                "date": key[1],
                "base": row.point,
                "candidate": bb[key].point,
                "delta": bb[key].point - row.point,
                "percent": None
                if row.point == 0
                else (bb[key].point - row.point) / row.point * 100,
            }
            for key, row in aa.items()
        ],
    }


@router.get("/runs/{run_id}/export")
def export(run_id: str, db: Session = Depends(get_db), who: Principal = Depends(principal)):
    payload = results(run_id, db, who)
    wb = Workbook()
    ws = wb.active
    ws.title = "Forecasts"
    ws.append(["target_id", "date", "point", "unit", "provider", "p10", "p90"])
    _, _, snap = run_scope(db, run_id, who)
    units = {k.kpi_id: k.engineering_unit for k in catalogue(db, snap.unit_id, snap.set_version)}
    for row in payload["records"]:
        q = row["quantiles"] or {}
        ws.append(
            [
                row["target_id"],
                row["date"].isoformat(),
                row["point"],
                units[row["target_id"]],
                payload["provider"],
                q.get("0.1"),
                q.get("0.9"),
            ]
        )
    output = io.BytesIO()
    wb.save(output)
    return Response(
        output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="run-{run_id}.xlsx"'},
    )
