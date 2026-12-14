from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PreparedData:
    dates: pd.Series
    target: np.ndarray
    historical_drivers: dict[str, np.ndarray]
    future_dates: pd.Series
    future_drivers: dict[str, np.ndarray]


def read_csv(contents: bytes) -> pd.DataFrame:
    return pd.read_csv(BytesIO(contents))


def validate_and_prepare(
    history: pd.DataFrame,
    future: pd.DataFrame,
    date_col: str,
    target_col: str,
    driver_cols: list[str],
) -> PreparedData:
    if not driver_cols:
        raise ValueError("Select at least one driver KPI (Y).")
    required_history = {date_col, target_col, *driver_cols}
    required_future = {date_col, *driver_cols}
    missing_h = required_history - set(history.columns)
    missing_f = required_future - set(future.columns)
    if missing_h:
        raise ValueError(f"History is missing columns: {', '.join(sorted(missing_h))}")
    if missing_f:
        raise ValueError(f"Future plan is missing columns: {', '.join(sorted(missing_f))}")

    h = history.loc[:, [date_col, target_col, *driver_cols]].copy()
    f = future.loc[:, [date_col, *driver_cols]].copy()
    h[date_col] = pd.to_datetime(h[date_col], errors="coerce")
    f[date_col] = pd.to_datetime(f[date_col], errors="coerce")
    if h[date_col].isna().any() or f[date_col].isna().any():
        raise ValueError("Date column contains invalid dates.")
    if h[date_col].duplicated().any() or f[date_col].duplicated().any():
        raise ValueError("Dates must be unique in each file.")
    h = h.sort_values(date_col).reset_index(drop=True)
    f = f.sort_values(date_col).reset_index(drop=True)
    if f.empty:
        raise ValueError("Future plan must contain at least one row.")
    if f[date_col].iloc[0] <= h[date_col].iloc[-1]:
        raise ValueError("Future plan dates must start after the last history date.")
    if len(h) < 32:
        raise ValueError("Provide at least 32 historical rows; 3–5 seasonal cycles is preferable.")

    numeric_cols = [target_col, *driver_cols]
    for col in numeric_cols:
        h[col] = pd.to_numeric(h[col], errors="coerce")
    for col in driver_cols:
        f[col] = pd.to_numeric(f[col], errors="coerce")
    if h[numeric_cols].isna().any().any() or f[driver_cols].isna().any().any():
        raise ValueError("Target and driver KPI values must all be numeric and non-empty.")
    if not np.isfinite(h[numeric_cols].to_numpy()).all() or not np.isfinite(f[driver_cols].to_numpy()).all():
        raise ValueError("Target and driver KPI values must be finite.")

    return PreparedData(
        dates=h[date_col],
        target=h[target_col].to_numpy(dtype=np.float32),
        historical_drivers={c: h[c].to_numpy(dtype=np.float32) for c in driver_cols},
        future_dates=f[date_col],
        future_drivers={c: f[c].to_numpy(dtype=np.float32) for c in driver_cols},
    )


def make_sample_data(periods: int = 180, horizon: int = 30) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(42)
    dates = pd.date_range("2025-01-01", periods=periods, freq="D")
    future_dates = pd.date_range(dates[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")
    labor = 90 + 8 * np.sin(np.arange(periods) * 2 * np.pi / 7) + rng.normal(0, 2, periods)
    material = 105 + np.linspace(0, 12, periods) + rng.normal(0, 3, periods)
    output = 0.72 * labor + 0.48 * material + 5 * np.sin(np.arange(periods) * 2 * np.pi / 7) + rng.normal(0, 3, periods)
    future_labor = 96 + 8 * np.sin(np.arange(periods, periods + horizon) * 2 * np.pi / 7)
    future_material = 120 + np.linspace(0, 4, horizon)
    history = pd.DataFrame({"date": dates, "production_output": output, "labor_hours": labor, "material_input": material})
    future = pd.DataFrame({"date": future_dates, "labor_hours": future_labor, "material_input": future_material})
    return history, future
