import json

import numpy as np
import pandas as pd
import pytest

from vizflow.prophet_eda import decompose, seasonality_plan


def test_daily_cadence_supports_weekly_and_monthly_not_daily_or_short_yearly():
    cadence, plan = seasonality_plan(pd.date_range("2024-01-01", periods=366, freq="D"))
    assert cadence == 1
    assert {p["name"] for p in plan if p["estimated"]} == {"weekly", "monthly"}


def test_monthly_cadence_only_estimates_yearly_with_two_years():
    _, plan = seasonality_plan(pd.date_range("2024-01-01", periods=25, freq="MS"))
    assert {p["name"] for p in plan if p["estimated"]} == {"yearly"}


def test_hourly_data_and_yearly_data():
    _, hourly = seasonality_plan(pd.date_range("2024-01-01", periods=24 * 20, freq="h"))
    assert {p["name"] for p in hourly if p["estimated"]} == {"daily", "weekly"}
    _, annual = seasonality_plan(pd.date_range("2020-01-01", periods=8, freq="YS"))
    assert not any(p["estimated"] for p in annual)


def test_actual_prophet_fit_recovers_weekly_pattern_and_trend():
    dates = pd.date_range("2024-01-01", periods=120, freq="D")
    values = 100 + np.arange(120) * 0.5 + 12 * np.sin(np.arange(120) * 2 * np.pi / 7)
    result = decompose(json.dumps([[d.isoformat(), float(v)] for d, v in zip(dates, values)]))
    weekly = next(p for p in result["components"] if p["name"] == "weekly")
    assert weekly["strength"] > 0.9
    assert result["rows"][-1]["trend"] - result["rows"][0]["trend"] > 50
    assert len(result["rows"]) == 120
    json.dumps(result, allow_nan=False)


def test_short_and_duplicate_data_are_rejected():
    with pytest.raises(ValueError, match="eight"):
        decompose(json.dumps([["2024-01-01", 1]]))
    with pytest.raises(ValueError, match="Duplicate"):
        decompose(json.dumps([["2024-01-01", 1]] * 8))
