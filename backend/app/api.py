from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from prod_simulator.model import load_timesfm

from .config import get_settings
from .database import get_db
from .deps import get_workspace
from .demo import clear_demo, seed_demo
from .forecasting import execute_run
from .models import ForecastConfig, ForecastRun, KPI, KPIValue, SourceType, Workspace
from .schemas import (
    APIConnector,
    ForecastConfigCreate,
    ForecastConfigRead,
    ForecastRunRead,
    FuturePlanRequest,
    KPICreate,
    KPIRead,
    KPIUpdate,
    ValueBatch,
    ValueRead,
)
from .services import fetch_api_rows, parse_csv, upsert_values

router = APIRouter(prefix="/api/v1")


def scoped_kpi(db: Session, workspace: Workspace, kpi_id: str) -> KPI:
    kpi = db.get(KPI, kpi_id)
    if not kpi or kpi.workspace_id != workspace.id:
        raise HTTPException(404, "KPI not found")
    return kpi


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/summary")
def summary(workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)) -> dict:
    return {
        "kpis": db.scalar(select(func.count()).select_from(KPI).where(KPI.workspace_id == workspace.id)),
        "data_points": db.scalar(select(func.count()).select_from(KPIValue).where(KPIValue.workspace_id == workspace.id)),
        "forecast_configs": db.scalar(select(func.count()).select_from(ForecastConfig).where(ForecastConfig.workspace_id == workspace.id)),
        "workspace": workspace.name,
        "demo_mode": get_settings().demo_mode,
    }


@router.post("/demo/reset")
def reset_demo(workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)) -> dict:
    if not get_settings().demo_mode:
        raise HTTPException(404, "Demo mode is disabled")
    return seed_demo(db, workspace, reset=True)


@router.delete("/demo/data")
def clear_demo_data(workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)) -> dict:
    if not get_settings().demo_mode:
        raise HTTPException(404, "Demo mode is disabled")
    return clear_demo(db, workspace)


@router.post("/demo/load")
def load_demo_data(workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)) -> dict:
    if not get_settings().demo_mode:
        raise HTTPException(404, "Demo mode is disabled")
    return seed_demo(db, workspace)


@router.get("/kpis", response_model=list[KPIRead])
def list_kpis(workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    return db.scalars(select(KPI).where(KPI.workspace_id == workspace.id).order_by(KPI.name)).all()


@router.get("/kpis/sparklines")
def kpi_sparklines(points: int = 30, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)) -> dict:
    result = {}
    for kpi_id in db.scalars(select(KPI.id).where(KPI.workspace_id == workspace.id)):
        rows = db.execute(
            select(KPIValue.observed_at, KPIValue.value)
            .where(KPIValue.workspace_id == workspace.id, KPIValue.kpi_id == kpi_id)
            .order_by(KPIValue.observed_at.desc())
            .limit(min(max(points, 5), 90))
        ).all()
        result[kpi_id] = [
            {"date": date.isoformat(), "value": value}
            for date, value in reversed(rows)
        ]
    return result


@router.post("/kpis", response_model=KPIRead, status_code=201)
def create_kpi(payload: KPICreate, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    kpi = KPI(workspace_id=workspace.id, **payload.model_dump())
    db.add(kpi)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "KPI code already exists")
    db.refresh(kpi)
    return kpi


@router.patch("/kpis/{kpi_id}", response_model=KPIRead)
def update_kpi(kpi_id: str, payload: KPIUpdate, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    kpi = scoped_kpi(db, workspace, kpi_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(kpi, key, value)
    db.commit()
    return kpi


@router.delete("/kpis/{kpi_id}", status_code=204)
def delete_kpi(kpi_id: str, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    db.delete(scoped_kpi(db, workspace, kpi_id))
    db.commit()


@router.get("/kpis/{kpi_id}/values", response_model=list[ValueRead])
def list_values(kpi_id: str, limit: int = 500, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    scoped_kpi(db, workspace, kpi_id)
    return db.scalars(select(KPIValue).where(KPIValue.workspace_id == workspace.id, KPIValue.kpi_id == kpi_id).order_by(KPIValue.observed_at.desc()).limit(min(limit, 5000))).all()


@router.post("/kpis/{kpi_id}/future-plan")
def create_future_plan(
    kpi_id: str,
    payload: FuturePlanRequest,
    workspace: Workspace = Depends(get_workspace),
    db: Session = Depends(get_db),
):
    driver = scoped_kpi(db, workspace, kpi_id)
    target = scoped_kpi(db, workspace, payload.target_kpi_id)
    target_cutoff = db.scalar(
        select(func.max(KPIValue.observed_at)).where(
            KPIValue.workspace_id == workspace.id, KPIValue.kpi_id == target.id
        )
    )
    if not target_cutoff:
        raise HTTPException(422, "Target KPI needs historical data before a Y plan can be created")
    history_rows = db.execute(
        select(KPIValue.observed_at, KPIValue.value)
        .where(
            KPIValue.workspace_id == workspace.id,
            KPIValue.kpi_id == driver.id,
            KPIValue.observed_at <= target_cutoff,
        )
        .order_by(KPIValue.observed_at)
    ).all()
    if len(history_rows) < 2:
        raise HTTPException(422, "Driver KPI needs at least two historical values")
    frequency = {"hourly": "h", "daily": "D", "weekly": "W", "monthly": "MS"}.get(target.frequency, "D")
    dates = pd.date_range(pd.Timestamp(target_cutoff), periods=payload.horizon + 1, freq=frequency)[1:]
    history = np.asarray([row.value for row in history_rows], dtype=np.float32)
    if payload.mode == "manual":
        if len(payload.values) != payload.horizon:
            raise HTTPException(422, f"Manual plan requires exactly {payload.horizon} values")
        values = np.asarray(payload.values, dtype=float)
    elif payload.mode == "forecast":
        values, _ = load_timesfm(False).forecast(history, payload.horizon)
        values = np.asarray(values, dtype=float)
    else:
        recent = history[-min(30, len(history)):]
        rng = np.random.default_rng()
        trend = (recent[-1] - recent[0]) / max(1, len(recent) - 1)
        noise = max(float(np.std(recent)) * .18, abs(float(np.mean(recent))) * .005)
        values = recent[-1] + trend * np.arange(1, payload.horizon + 1) + rng.normal(0, noise, payload.horizon)
    rows = [{"observed_at": date.to_pydatetime(), "value": float(value)} for date, value in zip(dates, values)]
    upsert_values(db, workspace.id, driver.id, rows, SourceType.manual)
    return {
        "kpi_id": driver.id, "mode": payload.mode,
        "dates": [date.isoformat() for date in dates],
        "values": [float(value) for value in values],
    }


@router.post("/kpis/{kpi_id}/values/manual")
def add_manual(kpi_id: str, payload: ValueBatch, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    scoped_kpi(db, workspace, kpi_id)
    count = upsert_values(db, workspace.id, kpi_id, [item.model_dump() for item in payload.values], SourceType.manual)
    return {"inserted": count}


@router.post("/kpis/{kpi_id}/values/csv")
async def upload_csv(
    kpi_id: str,
    file: UploadFile = File(...),
    date_column: str = Form("date"),
    value_column: str = Form("value"),
    workspace: Workspace = Depends(get_workspace),
    db: Session = Depends(get_db),
):
    scoped_kpi(db, workspace, kpi_id)
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(415, "A CSV file is required")
    contents = await file.read()
    if len(contents) > 10_000_000:
        raise HTTPException(413, "CSV exceeds the 10 MB limit")
    rows = parse_csv(contents, date_column, value_column)
    return {"inserted": upsert_values(db, workspace.id, kpi_id, rows, SourceType.csv)}


@router.post("/kpis/{kpi_id}/values/api")
def pull_api(kpi_id: str, connector: APIConnector, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    kpi = scoped_kpi(db, workspace, kpi_id)
    rows = fetch_api_rows(connector)
    kpi.source_type, kpi.source_config = SourceType.api, connector.model_dump(exclude={"headers"})
    count = upsert_values(db, workspace.id, kpi_id, rows, SourceType.api)
    return {"inserted": count}


@router.get("/forecast-configs", response_model=list[ForecastConfigRead])
def list_configs(workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    return db.scalars(select(ForecastConfig).where(ForecastConfig.workspace_id == workspace.id).order_by(ForecastConfig.created_at.desc())).all()


@router.post("/forecast-configs", response_model=ForecastConfigRead, status_code=201)
def create_config(payload: ForecastConfigCreate, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    ids = {payload.target_kpi_id, *payload.driver_kpi_ids}
    count = db.scalar(select(func.count()).select_from(KPI).where(KPI.workspace_id == workspace.id, KPI.id.in_(ids)))
    if count != len(ids) or payload.target_kpi_id in payload.driver_kpi_ids:
        raise HTTPException(422, "Target and driver KPIs must be distinct and belong to this workspace")
    config = ForecastConfig(workspace_id=workspace.id, **payload.model_dump())
    db.add(config)
    db.commit()
    db.refresh(config)
    return config


@router.post("/forecast-configs/{config_id}/runs", response_model=ForecastRunRead, status_code=202)
def run_forecast(config_id: str, workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    config = db.get(ForecastConfig, config_id)
    if not config or config.workspace_id != workspace.id:
        raise HTTPException(404, "Forecast configuration not found")
    run = ForecastRun(workspace_id=workspace.id, config_id=config.id)
    db.add(run)
    db.commit()
    db.refresh(run)
    execute_run(db, run, config)
    return run


@router.get("/forecast-runs", response_model=list[ForecastRunRead])
def list_runs(workspace: Workspace = Depends(get_workspace), db: Session = Depends(get_db)):
    return db.scalars(select(ForecastRun).where(ForecastRun.workspace_id == workspace.id).order_by(ForecastRun.created_at.desc()).limit(50)).all()
