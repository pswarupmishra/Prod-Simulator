from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ForecastConfig, ForecastRun, KPI, KPIValue, RunStatus, SourceType, Workspace
from prod_simulator.model import load_timesfm


DEMO_CODES = {
    "crude_steel_output": ("Crude steel output", "tonnes/day", "Daily finished crude steel production"),
    "hot_metal_supply": ("Hot metal supply", "tonnes/day", "Blast furnace hot metal available to steelmaking"),
    "oxygen_flow": ("Oxygen availability", "Nm³/min", "Average oxygen flow available to converters"),
    "power_consumption": ("Power consumption", "MWh/day", "Electrical energy consumed by steelmaking operations"),
    "coke_rate": ("Coke rate", "kg/tHM", "Coke consumed per tonne of hot metal"),
    "mill_availability": ("Rolling mill availability", "%", "Scheduled rolling mill availability"),
}


def seed_demo(db: Session, workspace: Workspace, reset: bool = False) -> dict[str, int]:
    existing = db.scalar(select(KPI).where(KPI.workspace_id == workspace.id, KPI.code == "crude_steel_output"))
    if existing and not reset:
        return {"kpis": 0, "values": 0, "configs": 0, "runs": 0}
    if reset:
        for model in (ForecastRun, ForecastConfig, KPIValue, KPI):
            db.query(model).filter(model.workspace_id == workspace.id).delete(synchronize_session=False)
        db.commit()

    kpis: dict[str, KPI] = {}
    for code, (name, unit, description) in DEMO_CODES.items():
        kpi = KPI(
            workspace_id=workspace.id, name=name, code=code, unit=unit,
            description=description, frequency="daily", source_type=SourceType.csv,
            source_config={"demo": True},
        )
        db.add(kpi)
        kpis[code] = kpi
    db.flush()

    rng = np.random.default_rng(2026)
    history_days, horizon = 180, 30
    start = datetime(2026, 1, 1)
    t = np.arange(history_days + horizon)
    weekly = np.sin(2 * np.pi * t / 7)
    hot_metal = 14200 + 420 * weekly + 3.2 * t + rng.normal(0, 110, len(t))
    oxygen = 1850 + 65 * weekly + rng.normal(0, 24, len(t))
    power = 7850 + 180 * weekly + 1.4 * t + rng.normal(0, 70, len(t))
    coke = 355 - .06 * t + rng.normal(0, 3.2, len(t))
    mill = np.clip(91 + 3.5 * weekly + rng.normal(0, 1.1, len(t)), 82, 98)
    output = 0.69 * hot_metal + 1.55 * oxygen - 0.16 * power - 8.5 * coke + 48 * mill + rng.normal(0, 135, len(t))
    arrays = {
        "crude_steel_output": output[:history_days],
        "hot_metal_supply": hot_metal,
        "oxygen_flow": oxygen,
        "power_consumption": power,
        "coke_rate": coke,
        "mill_availability": mill,
    }
    value_count = 0
    for code, values in arrays.items():
        for index, value in enumerate(values):
            db.add(KPIValue(
                workspace_id=workspace.id, kpi_id=kpis[code].id,
                observed_at=start + timedelta(days=index), value=float(value), source=SourceType.csv,
            ))
            value_count += 1

    config = ForecastConfig(
        workspace_id=workspace.id, name="Steelmaking 30-day operating plan",
        target_kpi_id=kpis["crude_steel_output"].id,
        driver_kpi_ids=[kpis[c].id for c in ("hot_metal_supply", "oxygen_flow", "power_consumption", "coke_rate", "mill_availability")],
        horizon=horizon, positive_target=True,
    )
    db.add(config)
    db.flush()
    model = load_timesfm(True)
    target_context = output[:history_days].astype(np.float32)
    driver_arrays = {
        code: arrays[code].astype(np.float32)
        for code in ("hot_metal_supply", "oxygen_flow", "power_consumption", "coke_rate", "mill_availability")
    }
    baseline, baseline_quantiles = model.forecast(target_context, horizon)
    informed, informed_quantiles = model.forecast_with_drivers(target_context, driver_arrays)
    dates = [start + timedelta(days=history_days + i) for i in range(horizon)]
    run = ForecastRun(
        workspace_id=workspace.id, config_id=config.id, status=RunStatus.complete,
        result={
            "dates": [d.isoformat() for d in dates],
            "baseline": np.asarray(baseline).tolist(), "with_drivers": np.asarray(informed).tolist(),
            "baseline_quantiles": np.asarray(baseline_quantiles).tolist(),
            "with_drivers_quantiles": np.asarray(informed_quantiles).tolist(),
            "generated_at": datetime.utcnow().isoformat(), "demo": True, "model_generated": True,
        },
    )
    db.add(run)
    db.commit()
    return {"kpis": len(kpis), "values": value_count, "configs": 1, "runs": 1}


def clear_demo(db: Session, workspace: Workspace) -> dict[str, int]:
    counts = {}
    for model, key in (
        (ForecastRun, "runs"), (ForecastConfig, "configs"),
        (KPIValue, "values"), (KPI, "kpis"),
    ):
        counts[key] = db.query(model).filter(model.workspace_id == workspace.id).delete(synchronize_session=False)
    db.commit()
    return counts
