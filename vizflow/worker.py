import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select, update

from .config import get_settings
from .db import SessionLocal
from .forecasting import DeterministicProvider
from .forecasting.timesfm3_mlx import TimesFM3MlxProvider
from .models import Forecast, Run, RunStatus, ScenarioRevision
from .services import arrays_for_revision


def claim():
    now = datetime.now(timezone.utc)
    token = str(uuid.uuid4())
    with SessionLocal() as db:
        candidate = db.scalar(
            select(Run.id)
            .where(
                or_(
                    Run.status == RunStatus.queued,
                    (Run.status == RunStatus.running) & (Run.lease_expires_at < now),
                )
            )
            .order_by(Run.created_at)
            .limit(1)
        )
        if not candidate:
            return None
        result = db.execute(
            update(Run)
            .where(
                Run.id == candidate,
                or_(
                    Run.status == RunStatus.queued,
                    (Run.status == RunStatus.running) & (Run.lease_expires_at < now),
                ),
            )
            .values(
                status=RunStatus.running,
                claim_token=token,
                lease_expires_at=now + timedelta(minutes=10),
                started_at=now,
                attempts=Run.attempts + 1,
            )
        )
        if result.rowcount != 1:
            db.rollback()
            return None
        db.commit()
        return candidate, token


def provider(name):
    if name == "deterministic":
        return DeterministicProvider()
    if name in {"timesfm3_mlx", "timesfm3_auto", "timesfm3_torch", "vizflow_ai"}:
        from .forecasting.runtime import create_provider
        return create_provider()
    raise ValueError(f"unknown provider {name}")


def execute(run_id, token):
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        revision = db.get(ScenarioRevision, run.revision_id)
        try:
            y, c, _, snap = arrays_for_revision(db, revision)
            active = provider(run.provider)
            settings = run.provider_manifest.get("settings", {})
            output = active.forecast(y, c, revision.horizon_days, settings)
            for target_index, target in enumerate(revision.ordered_targets):
                for day_index in range(revision.horizon_days):
                    quantiles = (
                        None
                        if output.quantiles is None
                        else {
                            f"{level:.1f}": float(output.quantiles[target_index, day_index, idx])
                            for idx, level in enumerate(
                                [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
                            )
                        }
                    )
                    db.add(
                        Forecast(
                            run_id=run.id,
                            target_id=target,
                            plant_date=snap.cutoff + timedelta(days=day_index + 1),
                            point=float(output.point[target_index, day_index]),
                            quantiles=quantiles,
                        )
                    )
            fresh = db.get(Run, run_id)
            if fresh.claim_token != token:
                raise RuntimeError("worker lease lost")
            fresh.provider_manifest = {
                **active.manifest(),
                "input_shapes": {"Y": list(y.shape), "C": list(c.shape)},
            }
            fresh.status = RunStatus.completed
            fresh.completed_at = datetime.now(timezone.utc)
            fresh.lease_expires_at = None
            db.commit()
        except Exception as exc:
            db.rollback()
            failed = db.get(Run, run_id)
            if failed and failed.claim_token == token:
                failed.status = RunStatus.failed
                failed.error_code = "provider_failure"
                failed.error_detail = str(exc)[:1000]
                failed.completed_at = datetime.now(timezone.utc)
                failed.lease_expires_at = None
                db.commit()


def run_once():
    work = claim()
    if work:
        execute(*work)
        return True
    return False


def main():
    while True:
        if not run_once():
            time.sleep(get_settings().vizflow_worker_poll_seconds)


if __name__ == "__main__":
    main()
