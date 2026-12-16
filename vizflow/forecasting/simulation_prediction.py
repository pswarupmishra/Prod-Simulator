"""Align immutable saved run inputs with their historical scenario data."""

import hashlib
import json
import math
from calendar import monthrange
from datetime import date, timedelta
from threading import Lock

import numpy as np

from .base import ProviderError
from .model_parameters import ModelParameters

inference_lock = Lock()


def next_dates(last: date, interval: str, count: int):
    result = []
    for index in range(1, count + 1):
        if interval == "day":
            current = last + timedelta(days=index)
        else:
            step = {"month": 1, "quarter": 3, "year": 12}.get(interval)
            if step is None:
                raise ValueError("Unsupported timestamp interval")
            month_index = last.month - 1 + step * index
            year, month = last.year + month_index // 12, month_index % 12 + 1
            current = date(year, month, min(last.day, monthrange(year, month)[1]))
        result.append(current.isoformat())
    return result


def predict_saved_run(provider, dataset, run, mapping, parameters=None):
    parameters = ModelParameters.model_validate(parameters or {}).model_dump()
    x_ids, y_ids = mapping.x_kpi_ids, mapping.y_kpi_ids
    history = sorted(dataset.values, key=lambda row: row["date"])
    future = run.values
    if not y_ids or len(set(x_ids + y_ids)) != len(x_ids + y_ids):
        raise ValueError("The saved KPI mapping must contain distinct X predictors and Y targets.")
    if len(history) < 2 or len(history) > 16000 or not 1 <= len(future) <= 1000:
        raise ValueError(
            "VizFlow AI requires 2–16,000 historical periods and 1–1,000 simulation periods."
        )
    dates = [row["date"] for row in history]
    if len(set(dates)) != len(dates):
        raise ValueError("Historical data contains duplicate timestamps.")
    expected_history = [
        dates[0],
        *next_dates(date.fromisoformat(dates[0]), dataset.interval, len(history) - 1),
    ]
    if dates != expected_history:
        raise ValueError(
            "Historical timestamps do not match the dataset interval. Correct the dataset before predicting."
        )
    if run.interval != dataset.interval or len(future) != run.number_of_periods:
        raise ValueError("The saved run interval or period count is inconsistent with its dataset.")
    if [row["date"] for row in future] != next_dates(
        date.fromisoformat(dates[-1]), run.interval, len(future)
    ):
        raise ValueError("Simulation dates must continue immediately after the historical dataset.")

    def matrix(rows, ids):
        for row in rows:
            for key in ids:
                value = row.get(key)
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                ):
                    raise ValueError(
                        f"Missing or invalid numeric data for KPI {key} on {row['date']}. No values are imputed."
                    )
        return np.array([[row[key] for row in rows] for key in ids], dtype=np.float32).reshape(
            len(ids), len(rows)
        )

    y = matrix(history, y_ids)
    c = matrix(history + future, x_ids)
    output = provider.forecast(y, c, len(future), parameters)
    quantiles = output.quantiles
    if quantiles is None or quantiles.shape != (len(y_ids), len(future), 9):
        raise ProviderError("TimesFM did not return the expected target quantiles")
    if not np.isfinite(quantiles).all() or np.any(np.diff(quantiles, axis=2) < 0):
        raise ProviderError("TimesFM returned invalid or unordered quantiles")
    values = [
        dict(
            date=row["date"],
            **{
                key: {
                    "min": float(quantiles[k, index, 0]),
                    "median": float(quantiles[k, index, 4]),
                    "max": float(quantiles[k, index, 8]),
                }
                for k, key in enumerate(y_ids)
            },
        )
        for index, row in enumerate(future)
    ]
    digest = hashlib.sha256(
        json.dumps(
            {"history": history, "inputs": future, "x": x_ids, "y": y_ids, "parameters": parameters}, sort_keys=True
        ).encode()
    ).hexdigest()
    return values, {
        **provider.manifest(),
        "model": "TimesFM 3.0",
        "parameters": parameters,
        "effective_context_periods": min(len(history), parameters['max_context_length']),
        "input_sha256": digest,
        "mapping_version_id": mapping.id,
        "historical_dataset_id": dataset.id,
        "x_kpi_ids": x_ids,
        "y_kpi_ids": y_ids,
        "historical_periods": len(history),
        "horizon": len(future),
        "input_shapes": {"Y": list(y.shape), "C": list(c.shape)},
        "quantile_levels": {"min": 0.1, "median": 0.5, "max": 0.9},
        "bounds_note": "Min/Max are P10/P90 uncertainty estimates, not guaranteed extrema.",
    }
