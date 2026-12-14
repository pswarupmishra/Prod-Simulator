from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from prod_simulator.model import load_timesfm
from .models import ForecastConfig, ForecastRun, KPI, KPIValue, RunStatus


FREQUENCIES = {"hourly": "h", "daily": "D", "weekly": "W", "monthly": "MS"}


def _series(db: Session, workspace_id: str, kpi_id: str) -> pd.Series:
    rows = db.execute(
        select(KPIValue.observed_at, KPIValue.value)
        .where(KPIValue.workspace_id == workspace_id, KPIValue.kpi_id == kpi_id)
        .order_by(KPIValue.observed_at)
    ).all()
    if not rows:
        raise HTTPException(422, f"KPI {kpi_id} has no data")
    return pd.Series({pd.Timestamp(date): value for date, value in rows}, dtype=float).sort_index()


def execute_run(db: Session, run: ForecastRun, config: ForecastConfig) -> None:
    run.status = RunStatus.running
    db.commit()
    try:
        target_kpi = db.get(KPI, config.target_kpi_id)
        if not target_kpi or target_kpi.workspace_id != run.workspace_id:
            raise ValueError("Target KPI is unavailable")
        target = _series(db, run.workspace_id, config.target_kpi_id)
        cutoff = target.index.max()
        freq = FREQUENCIES.get(target_kpi.frequency, "D")
        future_dates = pd.date_range(cutoff, periods=config.horizon + 1, freq=freq)[1:]
        history_dates = target.index
        drivers: list[np.ndarray] = []
        for kpi_id in config.driver_kpi_ids:
            driver = _series(db, run.workspace_id, kpi_id)
            if driver.reindex(future_dates).isna().any():
                raise ValueError(f"Driver KPI {kpi_id} must contain one planned value for every future period")
            aligned = driver.reindex(history_dates.union(future_dates)).interpolate(method="time").ffill().bfill()
            drivers.append(aligned.reindex(history_dates.union(future_dates)).to_numpy(np.float32))

        model = load_timesfm(config.positive_target)
        baseline, baseline_q = model.forecast(target.to_numpy(np.float32), config.horizon)
        informed, informed_q = model.forecast_with_drivers(
            target.to_numpy(np.float32),
            {str(i): values for i, values in enumerate(drivers)},
        )
        run.result = {
            "dates": [date.isoformat() for date in future_dates],
            "baseline": np.asarray(baseline).tolist(),
            "with_drivers": np.asarray(informed).tolist(),
            "baseline_quantiles": np.asarray(baseline_q).tolist(),
            "with_drivers_quantiles": np.asarray(informed_q).tolist(),
            "generated_at": datetime.utcnow().isoformat(),
        }
        run.status = RunStatus.complete
    except Exception as exc:
        run.status = RunStatus.failed
        run.error = str(exc)
    db.commit()
