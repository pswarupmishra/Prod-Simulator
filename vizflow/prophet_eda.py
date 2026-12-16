"""Historical, additive Prophet decomposition; never extrapolates missing periods."""

import itertools
import json
from functools import lru_cache
from threading import BoundedSemaphore

import numpy as np
import pandas as pd

_fits = BoundedSemaphore(2)


def analyze(serialized: str):
    if not _fits.acquire(blocking=False):
        raise RuntimeError("Analysis is busy; try again shortly.")
    try:
        return decompose(serialized)
    finally:
        _fits.release()


def seasonality_plan(dates):
    steps = np.array([(b - a).total_seconds() / 86400 for a, b in itertools.pairwise(dates)])
    cadence = float(np.median(steps))
    span = (dates[-1] - dates[0]).total_seconds() / 86400 + cadence
    elapsed = np.array([(date - dates[0]).total_seconds() / 86400 for date in dates])
    plan = []
    for name, period, order in [
        ("daily", 1, 3),
        ("weekly", 7, 3),
        ("monthly", 30.4375, 3),
        ("yearly", 365.25, 5),
    ]:
        supported = cadence <= period / 4
        enough = (
            span >= period * (3 if name == "monthly" else 2)
            and len(dates) >= (3 if name == "monthly" else 2) * 4
        )
        fourier = min(order, max(1, int(period / cadence / 2) - 1))
        angles = elapsed[:, None] * 2 * np.pi / period * np.arange(1, fourier + 1)
        design = np.column_stack([np.ones(len(dates)), np.sin(angles), np.cos(angles)])
        covered = bool(np.linalg.matrix_rank(design, tol=1e-6) == 2 * fourier + 1)
        enough = enough and len(dates) >= 2 * fourier + 2
        reason = (
            "Timestamp spacing is too coarse for this cycle."
            if not supported
            else "Not enough history: two cycles required (three for monthly)."
            if not enough
            else "Observed timestamps do not cover enough distinct phases of this cycle."
            if not covered
            else "Estimated at observed timestamps; not a significance test."
        )
        plan.append(
            {
                "name": name,
                "period": period,
                "fourier_order": fourier,
                "estimated": supported and enough and covered,
                "reason": reason,
            }
        )
    return cadence, plan


@lru_cache(maxsize=24)
def decompose(serialized: str):
    from prophet import Prophet

    records = json.loads(serialized)
    if len(records) > 10000:
        raise ValueError("VizFlow AI analysis supports at most 10,000 observations per KPI.")
    frame = pd.DataFrame(records, columns=["ds", "y"])
    frame["ds"] = pd.to_datetime(frame.ds, utc=True, errors="coerce").dt.tz_localize(None)
    frame["y"] = pd.to_numeric(frame.y, errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna().sort_values("ds")
    if frame.ds.duplicated().any():
        raise ValueError("Duplicate timestamps must be resolved before analysis.")
    if len(frame) < 8:
        raise ValueError("At least eight timestamped numeric observations are required.")
    cadence, components = seasonality_plan(pd.DatetimeIndex(frame.ds))
    model = Prophet(
        daily_seasonality=False,
        weekly_seasonality=False,
        yearly_seasonality=False,
        uncertainty_samples=0,
    )
    for item in components:
        if item["estimated"]:
            model.add_seasonality(item["name"], item["period"], item["fourier_order"])
    model.fit(frame, seed=42)
    prediction = model.predict(frame[["ds"]])
    residual = frame.y.to_numpy() - prediction.yhat.to_numpy()
    for item in components:
        if item["estimated"]:
            effect = prediction[item["name"]].to_numpy()
            denominator = float(np.var(effect + residual))
            item["strength"] = (
                max(0.0, 1 - float(np.var(residual)) / denominator) if denominator else 0.0
            )
            item["amplitude"] = float(np.ptp(effect))
            # Cycle profiles are averages of fitted effects at observed phases only.
            phase = {
                "daily": frame.ds.dt.hour + frame.ds.dt.minute / 60,
                "weekly": frame.ds.dt.day_of_week,
                "monthly": frame.ds.dt.day,
                "yearly": frame.ds.dt.month,
            }[item["name"]]
            profile = (
                pd.DataFrame({"phase": phase.to_numpy(), "value": effect}).groupby("phase").mean()
            )
            item["profile"] = [
                {"phase": float(index), "value": float(row.value)}
                for index, row in profile.iterrows()
            ]
    return {
        "model": "Prophet",
        "observations": len(frame),
        "cadence_days": cadence,
        "components": components,
        "rows": [
            {
                "date": date.isoformat(),
                "actual": float(actual),
                "trend": float(trend),
                "fitted": float(fitted),
            }
            for date, actual, trend, fitted in zip(
                frame.ds, frame.y, prediction.trend, prediction.yhat
            )
        ],
    }
