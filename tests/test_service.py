import numpy as np
import pandas as pd

from prod_simulator.data import PreparedData
from prod_simulator.service import ForecastRequest, run_simulation


class FakeForecaster:
    def forecast(self, target, horizon):
        q = np.tile(np.arange(9, dtype=float), (horizon, 1))
        return np.arange(horizon, dtype=float), q

    def forecast_with_drivers(self, target, drivers):
        assert all(len(v) == len(target) + 3 for v in drivers.values())
        return np.arange(3, dtype=float) + 10, np.array([])


def test_simulation_builds_both_scenarios():
    data = PreparedData(
        dates=pd.Series(pd.date_range("2025-01-01", periods=32)),
        target=np.arange(32, dtype=np.float32),
        historical_drivers={"labor": np.arange(32, dtype=np.float32)},
        future_dates=pd.Series(pd.date_range("2025-02-02", periods=3)),
        future_drivers={"labor": np.array([32, 33, 34], dtype=np.float32)},
    )
    result = run_simulation(ForecastRequest(data), FakeForecaster())
    np.testing.assert_array_equal(result.baseline, [0, 1, 2])
    np.testing.assert_array_equal(result.with_drivers, [10, 11, 12])
    np.testing.assert_array_equal(result.impact, [10, 10, 10])
    np.testing.assert_array_equal(result.lower_80, [0, 0, 0])
    np.testing.assert_array_equal(result.upper_80, [8, 8, 8])
