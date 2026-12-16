import hashlib
import json
import math
from datetime import date, datetime, timedelta, timezone

import numpy as np
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import KPIDefinition, Observation, PlanCell, ScenarioRevision, Snapshot


def catalogue(db: Session, unit_id: str, set_version: int):
    return list(
        db.scalars(
            select(KPIDefinition)
            .where(KPIDefinition.unit_id == unit_id, KPIDefinition.set_version == set_version)
            .order_by(KPIDefinition.kpi_id)
        )
    )


def assert_unit(caller_units: set[str], unit_id: str):
    if "*" not in caller_units and unit_id not in caller_units:
        raise HTTPException(403, detail={"code": "unit_access_denied", "unit_id": unit_id})


def create_snapshot(
    db: Session, unit_id: str, set_version: int, cutoff: date, history_days: int
) -> Snapshot:
    start = cutoff - timedelta(days=history_days - 1)
    as_of = datetime.now(timezone.utc)
    kpis = catalogue(db, unit_id, set_version)
    if len(kpis) < 4:
        raise HTTPException(
            422, detail={"code": "invalid_catalogue", "message": "at least four KPIs are required"}
        )
    chosen = []
    for kpi in kpis:
        rows = list(
            db.scalars(
                select(Observation)
                .where(
                    Observation.unit_id == unit_id,
                    Observation.kpi_id == kpi.kpi_id,
                    Observation.plant_date.between(start, cutoff),
                    Observation.available_at <= as_of,
                )
                .order_by(Observation.plant_date, Observation.available_at.desc())
            )
        )
        latest = {}
        for row in rows:
            latest.setdefault(row.plant_date, row)
        if len(latest) != history_days:
            raise HTTPException(
                422,
                detail={
                    "code": "incomplete_history",
                    "kpi_id": kpi.kpi_id,
                    "expected": history_days,
                    "actual": len(latest),
                },
            )
        chosen.extend(latest.values())
    ids = sorted(row.id for row in chosen)
    digest = hashlib.sha256(json.dumps(ids).encode()).hexdigest()
    existing = db.scalar(select(Snapshot).where(Snapshot.content_hash == digest))
    if existing:
        return existing
    snap = Snapshot(
        unit_id=unit_id,
        set_version=set_version,
        cutoff=cutoff,
        as_of=as_of,
        history_days=history_days,
        observation_ids=ids,
        content_hash=digest,
    )
    db.add(snap)
    db.flush()
    return snap


def validate_revision(db: Session, revision: ScenarioRevision) -> dict:
    snap = db.get(Snapshot, revision.snapshot_id)
    kpis = catalogue(db, snap.unit_id, snap.set_version)
    ids = {k.kpi_id for k in kpis}
    targets = revision.ordered_targets
    errors, warnings = [], []
    if len(targets) != 3 or len(set(targets)) != 3:
        errors.append(
            {"code": "target_count", "message": "exactly three distinct targets are required"}
        )
    for target in targets:
        if target not in ids:
            errors.append({"code": "unknown_target", "kpi_id": target})
    inputs = sorted(ids - set(targets))
    cells = list(db.scalars(select(PlanCell).where(PlanCell.revision_id == revision.id)))
    by_key = {(c.kpi_id, c.plant_date): c for c in cells}
    expected_dates = [snap.cutoff + timedelta(days=i) for i in range(1, revision.horizon_days + 1)]
    for kpi in inputs:
        history = list(
            db.scalars(
                select(Observation.value).where(
                    Observation.id.in_(snap.observation_ids), Observation.kpi_id == kpi
                )
            )
        )
        low, high = min(history), max(history)
        for day in expected_dates:
            cell = by_key.get((kpi, day))
            if cell is None:
                errors.append({"code": "missing_plan_cell", "kpi_id": kpi, "date": day.isoformat()})
            elif not math.isfinite(cell.value):
                errors.append({"code": "non_finite", "kpi_id": kpi, "date": day.isoformat()})
            elif cell.value < low or cell.value > high:
                wid = hashlib.sha256(
                    f"{revision.id}:{kpi}:{day}:{cell.value}".encode()
                ).hexdigest()[:16]
                warnings.append(
                    {
                        "id": wid,
                        "code": "outside_history",
                        "kpi_id": kpi,
                        "date": day.isoformat(),
                        "min": low,
                        "max": high,
                    }
                )
    required = len(inputs) * revision.horizon_days
    complete = required - sum(1 for e in errors if e["code"] == "missing_plan_cell")
    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "completion": {"complete": complete, "required": required},
        "inputs": inputs,
    }


def arrays_for_revision(db: Session, revision: ScenarioRevision):
    snap = db.get(Snapshot, revision.snapshot_id)
    validation = validate_revision(db, revision)
    if not validation["valid"]:
        raise ValueError("revision is invalid")
    observation_map = {
        row.id: row
        for row in db.scalars(select(Observation).where(Observation.id.in_(snap.observation_ids)))
    }

    def series(kpi):
        rows = sorted(
            (r for r in observation_map.values() if r.kpi_id == kpi), key=lambda r: r.plant_date
        )
        return [r.value for r in rows]

    y = np.asarray([series(k) for k in revision.ordered_targets], dtype=np.float32)
    inputs = validation["inputs"]
    x = np.asarray([series(k) for k in inputs], dtype=np.float32)
    cells = list(db.scalars(select(PlanCell).where(PlanCell.revision_id == revision.id)))
    p = np.asarray(
        [
            [
                c.value
                for c in sorted((c for c in cells if c.kpi_id == k), key=lambda c: c.plant_date)
            ]
            for k in inputs
        ],
        dtype=np.float32,
    )
    c = np.concatenate([x, p], axis=1)
    return y, c, inputs, snap
